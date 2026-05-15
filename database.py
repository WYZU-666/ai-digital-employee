"""
知识库数据库模块 + 对话历史持久化
使用 SQLite 持久化存储
"""
import sqlite3
import os
import json
from typing import Dict, List, Optional
from datetime import datetime
from logging_config import setup_logger
logger = setup_logger()

# 数据库路径（基于项目目录的相对路径，换电脑也能用）
_PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(_PROJECT_DIR, "数据库", "knowledge.db")


def init_db():
    """初始化数据库"""
    # 确保目录存在
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 创建知识库表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS knowledge (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 创建对话历史表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS chat_sessions (
            session_id TEXT PRIMARY KEY,
            title TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            user_id TEXT DEFAULT 'legacy'
        )
    ''')

    # 创建对话消息表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            source TEXT DEFAULT 'llm',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (session_id) REFERENCES chat_sessions(session_id)
        )
    ''')

    # 兼容旧表：如果 user_id 列不存在则自动添加
    cursor.execute("PRAGMA table_info(chat_sessions)")
    columns = [col[1] for col in cursor.fetchall()]
    if 'user_id' not in columns:
        cursor.execute('ALTER TABLE chat_sessions ADD COLUMN user_id TEXT DEFAULT "legacy"')

    # 创建访问日志表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS access_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT DEFAULT '',
            session_id TEXT DEFAULT '',
            action TEXT NOT NULL,
            detail TEXT DEFAULT '',
            ip TEXT DEFAULT '',
            user_agent TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    # 创建索引加速按日期查询
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_access_logs_date ON access_logs(created_at)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_access_logs_device ON access_logs(device_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_access_logs_action ON access_logs(action)')

    # 创建问答反馈表
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS qa_feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id INTEGER,
            session_id TEXT DEFAULT '',
            question TEXT DEFAULT '',
            answer TEXT DEFAULT '',
            source TEXT DEFAULT '',
            feedback TEXT NOT NULL,
            comment TEXT DEFAULT '',
            device_id TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (message_id) REFERENCES chat_messages(id)
        )
    ''')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_qa_feedback_feedback ON qa_feedback(feedback)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_qa_feedback_session ON qa_feedback(session_id)')

    conn.commit()
    conn.close()
    logger.info(f"数据库初始化完成: {DB_PATH}")


def add_knowledge(key: str, value: str) -> bool:
    """添加知识到数据库"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT OR REPLACE INTO knowledge (key, value) VALUES (?, ?)
        ''', (key, value))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        logger.error(f"添加知识失败: {e}", exc_info=True)
        return False


def get_knowledge(key: str) -> Optional[str]:
    """获取单条知识"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('SELECT value FROM knowledge WHERE key = ?', (key,))
    result = cursor.fetchone()
    
    conn.close()
    
    return result[0] if result else None


def get_all_knowledge() -> Dict[str, str]:
    """获取所有知识"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('SELECT key, value FROM knowledge')
    results = cursor.fetchall()
    
    conn.close()
    
    return {row[0]: row[1] for row in results}


def delete_knowledge(key: str) -> bool:
    """删除知识"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM knowledge WHERE key = ?', (key,))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        logger.error(f"删除知识失败: {e}", exc_info=True)
        return False


def search_knowledge(query: str) -> List[str]:
    """搜索知识（关键词匹配）"""
    query_lower = query.lower()
    all_knowledge = get_all_knowledge()
    
    # 关键词映射
    keyword_map = {
        "公司": ["company_basic", "company_products", "company_solutions"],
        "业务": ["company_products", "company_solutions"],
        "产品": ["company_products", "product_avionics", "product_additive", "product_supplychain"],
        "服务": ["company_products", "company_solutions", "product_supplychain"],
        "做什么": ["company_basic", "company_products"],
        "介绍": ["company_basic"],
        "简介": ["company_basic"],
        "地址": ["company_contact", "contact_detail"],
        "电话": ["company_contact", "contact_detail"],
        "联系": ["company_contact", "contact_detail"],
        "伙伴": ["company_partners"],
        "合作": ["company_partners"],
        "客户": ["company_partners"],
        "文化": ["company_culture"],
        "荣誉": ["company_honor"],
        "资质": ["company_honor"],
        "发展": ["company_development"],
        "历程": ["company_development"],
        "新闻": ["news_company", "news_industry", "news_party"],
        "招聘": ["hr_recruit"],
        "工作": ["hr_recruit"],
        "方案": ["solution_additive_news", "solution_maintenance", "solution_other", "company_solutions"],
        "航空": ["product_avionics", "company_basic"],
        "电子": ["product_avionics"],
        "制造": ["product_additive", "solution_additive_news"],
        "3d": ["product_additive", "solution_additive_news"],
        "打印": ["product_additive", "solution_additive_news"],
        "供应链": ["product_supplychain"],
        "照明": ["product_avionics"],
        "航行灯": ["product_avionics"],
        "着陆灯": ["product_avionics"],
    }
    
    # 查找匹配的知识
    matched_keys = set()
    for keyword, keys in keyword_map.items():
        if keyword in query_lower:
            matched_keys.update(keys)
    
    # 收集所有匹配的内容
    results = []
    for key in matched_keys:
        if key in all_knowledge:
            results.append(all_knowledge[key])
    
    # 如果直接匹配key也加上
    for key, value in all_knowledge.items():
        if key.lower() in query_lower:
            results.append(value)
    
    return results


# ==================== 对话历史持久化 ====================

def save_message(session_id: str, role: str, content: str, source: str = "llm", device_id: str = "legacy"):
    """保存一条对话消息"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        # 确保session存在，并写入 device_id
        cursor.execute('''
            INSERT OR IGNORE INTO chat_sessions (session_id, title, user_id) VALUES (?, ?, ?)
        ''', (session_id, '', device_id))

        # 如果 session 已存在但 user_id 为 legacy，更新为当前 device_id
        cursor.execute('''
            UPDATE chat_sessions SET user_id = ? WHERE session_id = ? AND user_id = 'legacy'
        ''', (device_id, session_id))

        # 保存消息
        cursor.execute('''
            INSERT INTO chat_messages (session_id, role, content, source) VALUES (?, ?, ?, ?)
        ''', (session_id, role, content, source))

        # 更新session的updated_at
        cursor.execute('''
            UPDATE chat_sessions SET updated_at = CURRENT_TIMESTAMP WHERE session_id = ?
        ''', (session_id,))

        conn.commit()
        conn.close()
        return True
    except Exception as e:
        logger.error(f"保存消息失败: {e}", exc_info=True)
        return False


def get_session_messages(session_id: str, limit: int = 50) -> List[dict]:
    """获取某个session的对话历史（最近N条）"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT role, content, source FROM chat_messages 
        WHERE session_id = ? 
        ORDER BY id DESC LIMIT ?
    ''', (session_id, limit))
    
    rows = cursor.fetchall()
    conn.close()
    
    # 反转使时间顺序正确
    return [{"role": row[0], "content": row[1], "source": row[2]} for row in reversed(rows)]


def get_all_sessions(device_id: str = None, show_all: bool = False) -> List[dict]:
    """获取对话session列表
    device_id: 普通用户只看自己的会话
    show_all: 管理员看所有人的会话
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    if show_all:
        # 管理员：返回所有会话，附带 user_id
        cursor.execute('''
            SELECT cs.session_id, cs.title, cs.created_at, cs.updated_at,
                   COUNT(cm.id) as message_count, cs.user_id
            FROM chat_sessions cs
            LEFT JOIN chat_messages cm ON cs.session_id = cm.session_id
            GROUP BY cs.session_id
            ORDER BY cs.updated_at DESC
        ''')
    elif device_id:
        # 普通用户：只看自己的会话
        cursor.execute('''
            SELECT cs.session_id, cs.title, cs.created_at, cs.updated_at,
                   COUNT(cm.id) as message_count, cs.user_id
            FROM chat_sessions cs
            LEFT JOIN chat_messages cm ON cs.session_id = cm.session_id
            WHERE cs.user_id = ?
            GROUP BY cs.session_id
            ORDER BY cs.updated_at DESC
        ''', (device_id,))
    else:
        # 无 device_id 时返回空列表
        conn.close()
        return []

    rows = cursor.fetchall()
    conn.close()

    sessions = []
    for row in rows:
        sessions.append({
            "session_id": row[0],
            "title": row[1],
            "created_at": row[2],
            "updated_at": row[3],
            "message_count": row[4],
            "user_id": row[5] if len(row) > 5 else "legacy"
        })
    return sessions


def delete_session(session_id: str) -> bool:
    """删除一个session及其所有消息"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('DELETE FROM chat_messages WHERE session_id = ?', (session_id,))
        cursor.execute('DELETE FROM chat_sessions WHERE session_id = ?', (session_id,))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        logger.error(f"删除session失败: {e}", exc_info=True)
        return False


def clear_session_messages(session_id: str) -> bool:
    """清空一个session的所有消息，但保留session本身"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('DELETE FROM chat_messages WHERE session_id = ?', (session_id,))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        logger.error(f"清空session消息失败: {e}", exc_info=True)
        return False


def update_session_title(session_id: str, title: str) -> bool:
    """更新session标题（通常用第一条用户消息作为标题）"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE chat_sessions SET title = ? WHERE session_id = ?
        ''', (title, session_id))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        logger.error(f"更新标题失败: {e}", exc_info=True)
        return False


# ==================== 访问统计 ====================

def record_access(device_id: str = '', session_id: str = '', action: str = 'visit', detail: str = '', ip: str = '', user_agent: str = '') -> bool:
    """记录一条访问日志"""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO access_logs (device_id, session_id, action, detail, ip, user_agent)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (device_id, session_id, action, detail, ip, user_agent))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        logger.error(f"记录访问日志失败: {e}", exc_info=True)
        return False


def get_access_stats(days: int = 30) -> dict:
    """
    获取访问统计数据
    days: 统计最近N天的数据
    返回：overview, daily_trend, top_questions, source_distribution, hourly_distribution
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 1. 总览数据
    # 今日PV（页面访问）
    cursor.execute('''
        SELECT COUNT(*) FROM access_logs
        WHERE action = 'visit' AND created_at >= date('now', 'localtime')
    ''')
    today_pv = cursor.fetchone()[0]

    # 今日UV（独立设备）
    cursor.execute('''
        SELECT COUNT(DISTINCT device_id) FROM access_logs
        WHERE action = 'visit' AND device_id != '' AND created_at >= date('now', 'localtime')
    ''')
    today_uv = cursor.fetchone()[0]

    # 今日对话数
    cursor.execute('''
        SELECT COUNT(*) FROM access_logs
        WHERE action = 'chat' AND created_at >= date('now', 'localtime')
    ''')
    today_chats = cursor.fetchone()[0]

    # 今日活跃会话
    cursor.execute('''
        SELECT COUNT(DISTINCT session_id) FROM access_logs
        WHERE action = 'chat' AND session_id != '' AND created_at >= date('now', 'localtime')
    ''')
    today_sessions = cursor.fetchone()[0]

    # 总PV
    cursor.execute("SELECT COUNT(*) FROM access_logs WHERE action = 'visit'")
    total_pv = cursor.fetchone()[0]

    # 总对话
    cursor.execute("SELECT COUNT(*) FROM access_logs WHERE action = 'chat'")
    total_chats = cursor.fetchone()[0]

    overview = {
        "today_pv": today_pv,
        "today_uv": today_uv,
        "today_chats": today_chats,
        "today_sessions": today_sessions,
        "total_pv": total_pv,
        "total_chats": total_chats,
    }

    # 2. 每日趋势（最近N天）
    cursor.execute(f'''
        SELECT date(created_at, 'localtime') as day,
               COUNT(*) FILTER(WHERE action = 'visit') as pv,
               COUNT(DISTINCT device_id) FILTER(WHERE action = 'visit' AND device_id != '') as uv,
               COUNT(*) FILTER(WHERE action = 'chat') as chats
        FROM access_logs
        WHERE created_at >= date('now', '-{days} days', 'localtime')
        GROUP BY day
        ORDER BY day
    ''')
    daily_trend = [{"date": row[0], "pv": row[1] or 0, "uv": row[2] or 0, "chats": row[3] or 0} for row in cursor.fetchall()]

    # 3. 热门问题 Top 10
    cursor.execute(f'''
        SELECT detail, COUNT(*) as cnt
        FROM access_logs
        WHERE action = 'chat' AND detail != '' AND created_at >= date('now', '-{days} days', 'localtime')
        GROUP BY detail
        ORDER BY cnt DESC
        LIMIT 10
    ''')
    top_questions = [{"question": row[0], "count": row[1]} for row in cursor.fetchall()]

    # 4. 回复来源分布
    cursor.execute(f'''
        SELECT detail, COUNT(*) as cnt
        FROM access_logs
        WHERE action = 'source' AND detail != '' AND created_at >= date('now', '-{days} days', 'localtime')
        GROUP BY detail
        ORDER BY cnt DESC
    ''')
    source_dist = [{"source": row[0], "count": row[1]} for row in cursor.fetchall()]

    # 5. 小时分布（24小时）
    cursor.execute(f'''
        SELECT CAST(strftime('%H', created_at, 'localtime') AS INTEGER) as hour,
               COUNT(*) as cnt
        FROM access_logs
        WHERE action = 'visit' AND created_at >= date('now', '-{days} days', 'localtime')
        GROUP BY hour
        ORDER BY hour
    ''')
    hourly = [{"hour": row[0], "count": row[1]} for row in cursor.fetchall()]
    # 补齐24小时
    hourly_map = {h["hour"]: h["count"] for h in hourly}
    hourly_dist = [{"hour": h, "count": hourly_map.get(h, 0)} for h in range(24)]

    conn.close()

    return {
        "overview": overview,
        "daily_trend": daily_trend,
        "top_questions": top_questions,
        "source_distribution": source_dist,
        "hourly_distribution": hourly_dist,
    }


# ==================== 问答反馈 ====================

def save_feedback(message_id: int = None, session_id: str = '', question: str = '',
                  answer: str = '', source: str = '', feedback: str = '',
                  comment: str = '', device_id: str = '') -> bool:
    """
    保存一条问答反馈
    feedback: "up" | "down"
    """
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO qa_feedback (message_id, session_id, question, answer, source, feedback, comment, device_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (message_id, session_id, question, answer, source, feedback, comment, device_id))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        logger.error(f"保存反馈失败: {e}", exc_info=True)
        return False


def get_feedback_stats(days: int = 30) -> dict:
    """
    获取反馈统计数据
    返回总赞数、总踩数、好评率、每日趋势、最新反馈列表
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 总赞/总踩
    cursor.execute('''
        SELECT feedback, COUNT(*) FROM qa_feedback
        WHERE created_at >= date('now', '-? days', 'localtime')
        GROUP BY feedback
    ''', (days,))
    counts = {row[0]: row[1] for row in cursor.fetchall()}
    total_up = counts.get("up", 0)
    total_down = counts.get("down", 0)
    total = total_up + total_down
    rate = round(total_up / total * 100, 1) if total > 0 else 0

    # 每日趋势
    cursor.execute(f'''
        SELECT date(created_at, 'localtime') as day,
               COUNT(*) FILTER(WHERE feedback = 'up') as ups,
               COUNT(*) FILTER(WHERE feedback = 'down') as downs
        FROM qa_feedback
        WHERE created_at >= date('now', '-{days} days', 'localtime')
        GROUP BY day
        ORDER BY day
    ''')
    daily_trend = [{"date": row[0], "up": row[1] or 0, "down": row[2] or 0} for row in cursor.fetchall()]

    # 来源分布
    cursor.execute(f'''
        SELECT source, COUNT(*) as cnt,
               COUNT(*) FILTER(WHERE feedback = 'up') as ups
        FROM qa_feedback
        WHERE created_at >= date('now', '-{days} days', 'localtime')
        GROUP BY source
        ORDER BY cnt DESC
    ''')
    source_stats = [{"source": row[0], "total": row[1], "up": row[2] or 0,
                     "rate": round(row[2] / row[1] * 100, 1) if row[1] > 0 else 0} for row in cursor.fetchall()]

    # 最新反馈列表（最近20条）
    cursor.execute('''
        SELECT question, answer, feedback, comment, source, created_at
        FROM qa_feedback
        ORDER BY created_at DESC
        LIMIT 20
    ''')
    recent = [{"question": row[0][:100], "answer": row[1][:100],
               "feedback": row[2], "comment": row[3], "source": row[4],
               "created_at": row[5]} for row in cursor.fetchall()]

    conn.close()

    return {
        "total_up": total_up,
        "total_down": total_down,
        "total": total,
        "rate": rate,
        "daily_trend": daily_trend,
        "source_stats": source_stats,
        "recent_feedbacks": recent,
    }


# 初始化数据库
init_db()
