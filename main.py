"""
AI 数字员工 - 向量搜索版本 + 工具调用 + 工作流自动化 + 多Agent协作
功能：基础问答 + 向量知识库检索 + 外部API工具调用 + 工作流自动化 + 多Agent协作
"""

import os
import json
import re
from fastapi import FastAPI, HTTPException, UploadFile, File, Depends, Header
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List
from dotenv import load_dotenv
import requests
import shutil
from pathlib import Path
from datetime import datetime
from logging_config import setup_logger
logger = setup_logger()

# 导入向量库模块
from vector_store import (
    add_document, search_documents, 
    get_all_documents, delete_document
)

# 公共：清理 LLM 输出的乱码和重复字符（年份修复 + 文本清洗）
def clean_llm_response(text: str) -> str:
    """清理 LLM 回复中的乱码年份、重复字符等"""
    current_year = datetime.now().year

    def fix_year(match):
        year_str = match.group(0)
        try:
            year_val = int(year_str)
            if 2023 <= year_val <= current_year + 1:
                return year_str
        except ValueError:
            pass
        return str(current_year)

    text = re.sub(r'(20|2)\d{2,4}', fix_year, text)
    text = re.sub(r'\b(19|20)\d{2}\b', fix_year, text)
    text = re.sub(r'[D\ufffd@]+', '', text)
    text = re.sub(r'([，。！？])\1+', r'\1', text)
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'(.)\1{2,}', r'\1\1', text)
    text = re.sub(r'年年+', '年', text)
    text = re.sub(r'，+', '，', text)
    return text.strip()

# 导入工具调用模块
from tools import detect_tool_use, tool_manager

# 导入工作流模块
from workflow import detect_workflow_request, execute_workflow, list_available_workflows

# 导入多Agent协作模块
from agents.orchestrator import orchestrator

# 导入对话历史持久化模块
from database import (
    get_all_knowledge, save_message, get_session_messages,
    get_all_sessions, delete_session, update_session_title,
    clear_session_messages, record_access, get_access_stats,
    save_feedback, get_feedback_stats
)

# 导入统一配置（关键词路由、问候、阈值等）
from config import KEYWORD_ROUTES, KEYWORD_ROUTES_EN, CLARIFICATION_PATTERNS, SIMPLE_GREETINGS, VECTOR_DISTANCE_THRESHOLD, VECTOR_TOP_K, LOCATION_KEYWORDS

# 加载环境变量
load_dotenv()

# 创建 FastAPI 应用
app = FastAPI(title="AI 数字员工", version="3.2.0")

# 挂载静态文件
app.mount("/static", StaticFiles(directory="static"), name="static")

# 配置（从 .env 读取）
API_KEY = os.getenv("SILICONFLOW_API_KEY", "")
BASE_URL = os.getenv("SILICONFLOW_BASE_URL", "https://api.siliconflow.cn/v1")
MODEL = os.getenv("MODEL_NAME", "deepseek-ai/DeepSeek-V3")

# 启动校验：API Key 必须配置
if not API_KEY:
    logger.error("未找到 SILICONFLOW_API_KEY！请在 .env 文件中配置")
    logger.error("申请地址：https://siliconflow.cn")
    import sys
    sys.exit(1)

# 管理密码（从 .env 读取，无默认值）
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
if not ADMIN_PASSWORD:
    logger.warning("未配置 ADMIN_PASSWORD，管理后台将无法登录")

# 已验证的token存储（服务运行期间有效，重启需重新登录）
authenticated_tokens = set()

# ==================== 速率限制 ====================
from collections import defaultdict
import threading

# 速率限制配置（从 .env 读取，有默认值）
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "15"))  # 每分钟最多15条

# 多轮对话摘要配置
SUMMARY_THRESHOLD = int(os.getenv("SUMMARY_THRESHOLD", "20"))  # 超过多少轮触发摘要
SUMMARY_RECENT_TURNS = int(os.getenv("SUMMARY_RECENT_TURNS", "5"))  # 保留最近几轮原文
SUMMARY_CACHE: dict = {}  # session_id -> {"summary": str, "turn_count": int, "msg_ids": list}

# 二次过滤配置
ENABLE_RELEVANCE_FILTER = os.getenv("ENABLE_RELEVANCE_FILTER", "true").lower() == "true"  # 是否启用知识二次过滤

# 存储每个设备的请求时间戳列表
_rate_limit_store: dict = defaultdict(list)
_rate_lock = threading.Lock()


def check_rate_limit(device_id: str) -> bool:
    """
    检查设备是否超过速率限制。
    返回 True 表示允许请求，False 表示已超限。
    """
    if not device_id:
        return True  # 无 device_id 的请求不限制

    now = datetime.now().timestamp()
    window = 60  # 1分钟窗口

    with _rate_lock:
        timestamps = _rate_limit_store[device_id]
        # 清理超过1分钟的旧记录
        _rate_limit_store[device_id] = [t for t in timestamps if now - t < window]

        if len(_rate_limit_store[device_id]) >= RATE_LIMIT_PER_MINUTE:
            return False

        _rate_limit_store[device_id].append(now)
        return True


def verify_admin_token(authorization: str = Header(None)):
    """
    Admin接口认证依赖：从请求头 Authorization: Bearer <token> 验证身份
    未通过验证返回 401
    """
    if not authorization:
        raise HTTPException(status_code=401, detail="未提供认证Token，请先登录")
    
    # 支持 "Bearer xxx" 格式
    token = authorization
    if authorization.startswith("Bearer "):
        token = authorization[7:].strip()
    
    if token not in authenticated_tokens:
        raise HTTPException(status_code=401, detail="Token无效或已过期，请重新登录")
    
    return token


class LoginRequest(BaseModel):
    """登录请求"""
    password: str


@app.post("/login")
def login(request: LoginRequest):
    """密码验证，返回token"""
    if request.password == ADMIN_PASSWORD:
        import secrets
        token = secrets.token_hex(16)
        authenticated_tokens.add(token)
        return {"status": "success", "token": token}
    return {"status": "error", "message": "密码错误"}


@app.get("/auth/check")
def check_auth(token: str = ""):
    """检查token是否有效"""
    if token in authenticated_tokens:
        return {"status": "authenticated"}
    return {"status": "unauthorized"}, 401


class ChatRequest(BaseModel):
    """聊天请求模型"""
    message: str
    user_id: str = "default"
    session_id: str = "default"
    device_id: str = ""


class ChatResponse(BaseModel):
    """聊天响应模型"""
    reply: str
    source: str = "llm"


@app.get("/")
def root():
    """根路径，跳转到前端页面"""
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/static/index.html")


@app.get("/workflows")
def get_workflows():
    """获取所有可用的工作流列表"""
    from workflow import WORKFLOW_TEMPLATES
    workflows = []
    for wf_id, wf in WORKFLOW_TEMPLATES.items():
        workflows.append({
            "id": wf_id,
            "name": wf.get("name", wf_id),
            "description": wf.get("description", "")
        })
    return {"workflows": workflows}


# 关键词路由、问候等配置已统一到 config.py，从那里导入


def _detect_language(text: str) -> str:
    """
    简单语言检测：判断用户输入是中文还是英文。
    返回 'zh' 或 'en'。
    规则：中文字符占比超过 20% 判定为中文，否则为英文。
    """
    if not text:
        return "zh"
    chinese_chars = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
    ratio = chinese_chars / len(text)
    return "zh" if ratio > 0.2 else "en"


# 英文问候快速回复
SIMPLE_GREETINGS_EN = {
    "hello": "Hello! I'm the AI assistant of Aiwei Aviation Technology. How can I help you?",
    "hi": "Hi! How can I help you today?",
    "hey": "Hey! What can I do for you?",
    "thanks": "You're welcome! Feel free to ask if you have any other questions.",
    "thank you": "You're welcome! Happy to help.",
    "bye": "Goodbye! Have a great day!",
    "goodbye": "Goodbye! Feel free to reach out anytime.",
}


def _filter_relevant_knowledge(user_message: str, knowledge_text: str) -> str:
    """
    二次过滤：用 LLM 判断命中的知识是否真的和用户问题相关。
    返回过滤后的知识文本，全不相关时返回空字符串。
    """
    if not knowledge_text or not ENABLE_RELEVANCE_FILTER:
        return knowledge_text

    # 按双换行切分为独立条目
    pieces = [p.strip() for p in knowledge_text.split("\n\n") if p.strip()]
    if not pieces:
        return ""

    # 只有一条知识，跳过过滤（不值得额外调一次 LLM）
    if len(pieces) <= 1:
        return knowledge_text

    # 构建判断 prompt：列出所有知识条目，让 LLM 标记哪些相关
    numbered = "\n".join(f"[{i+1}] {p[:300]}" for i, p in enumerate(pieces))
    prompt = f"""用户问题：{user_message}

以下是从知识库检索到的内容：
{numbered}

请判断哪些条目与用户问题直接相关。
只返回相关条目的编号，用逗号分隔，如 "1,3"。
如果全部不相关，返回 "none"。
不要解释，只返回编号。"""

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    data = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "max_tokens": 50
    }

    try:
        resp = requests.post(
            f"{BASE_URL}/chat/completions",
            headers=headers,
            json=data,
            timeout=(5, 15)
        )
        resp.raise_for_status()
        answer = resp.json()["choices"][0]["message"]["content"].strip().lower()

        if "none" in answer:
            logger.info(f"二次过滤：全部不相关 | 问题={user_message[:50]}")
            return ""

        # 解析编号
        import re
        indices = re.findall(r'\d+', answer)
        relevant = []
        for idx in indices:
            i = int(idx) - 1
            if 0 <= i < len(pieces):
                relevant.append(pieces[i])

        if relevant:
            logger.info(f"二次过滤：{len(pieces)}条→{len(relevant)}条相关 | 问题={user_message[:50]}")
            return "\n\n".join(relevant)
        else:
            logger.info(f"二次过滤：解析失败，保留原始结果 | answer={answer}")
            return knowledge_text

    except Exception as e:
        logger.warning(f"二次过滤失败，保留原始结果: {e}")
        return knowledge_text


def get_relevant_knowledge(user_message: str) -> str:
    """
    智能获取相关知识，优先关键词匹配，再用向量搜索补充。
    自动检测语言，英文输入匹配英文知识，中文输入匹配中文知识。
    匹配后经过二次过滤，剔除与用户问题不相关的条目。
    """
    kb = get_all_knowledge()
    matched_keys = set()
    lang = _detect_language(user_message)
    
    # 1. 关键词路由匹配（优先级最高）— 根据语言选择路由表
    routes = KEYWORD_ROUTES_EN if lang == "en" else KEYWORD_ROUTES
    for keyword, keys in routes.items():
        if keyword in user_message.lower():
            for key in keys:
                matched_keys.add(key)
    
    raw_result = ""
    if matched_keys:
        results = []
        for key in matched_keys:
            if key in kb:
                results.append(kb[key])
        if results:
            raw_result = "\n\n".join(results)
    
    # 2. 向量搜索作为后备
    if not raw_result:
        kb_results = search_documents(user_message, top_k=VECTOR_TOP_K)
        if kb_results:
            raw_result = "\n\n".join(kb_results)
    
    if not raw_result:
        return ""
    
    # 3. 二次过滤：剔除不相关的知识条目
    return _filter_relevant_knowledge(user_message, raw_result)


# ==================== 上下文增强相关函数 ====================

# 需要结合上下文理解的追问模式（代词/省略/指代）
FOLLOWUP_PATTERNS = [
    # 代词追问：这个、那个、它、哪个
    r"^(这个|那个|它|哪个|哪种|什么意思|还有呢|具体点|详细点|再说一下|继续|怎么操作|怎么用|多少钱|什么价格|在哪|地址|电话|联系).{0,15}$",
    # 省略式追问：纯动词或短语开头
    r"^(多少钱|价格|地址|在哪|怎么买|怎么联系|电话|邮箱|怎么样|有什么|还有吗|能做吗|支持吗|是啥).{0,20}$",
    # 上一轮话题追问："第一个"、"上面说的"、"你刚才说的"
    r"^(第[一二三四五六七八九十\d]+个?|上面|刚才|之前|前面|你说的|你提到的).{0,15}$",
    # 简短确认："可以吗"、"行吗"、"好"、"嗯"后面跟问题
    r"^(好|好的|嗯|行|可以|对|是的).{0,5}(吗|呢|？|\?)$",
]


def is_followup_question(user_message: str, history: list) -> bool:
    """
    判断用户当前消息是否是需要结合上下文的追问。
    追问特征：代词、省略短语、指代上一轮话题。
    """
    if not history:
        return False
    msg = user_message.strip()
    # 太长的一般不是追问，是新问题
    if len(msg) > 30:
        return False
    import re
    for pattern in FOLLOWUP_PATTERNS:
        if re.match(pattern, msg, re.IGNORECASE):
            return True
    return False


def build_contextual_query(user_message: str, history: list) -> str:
    """
    将用户追问与最近对话历史结合，生成一个更完整的检索查询。
    用于知识库检索，让追问也能匹配到相关内容。
    """
    if not history:
        return user_message

    # 取最近3轮对话（最多6条消息）
    recent = history[-6:]

    # 提取关键信息片段用于拼接
    context_parts = []
    for msg in recent:
        role = msg.get("role", "")
        content = msg.get("content", "")
        # 跳过太长的内容（工具输出、知识库原文等）
        if len(content) > 200:
            # 截取前100字作为摘要
            content = content[:100] + "..."
        if role == "user" and content:
            context_parts.append(content)
        elif role == "assistant" and content:
            # AI回复取前80字作为上下文摘要
            content = content[:80] + "..."
            context_parts.append(content)

    # 拼接为检索查询：最近对话 + 当前问题
    if context_parts:
        combined = " ".join(context_parts) + " " + user_message
        # 控制总长度，避免 token 浪费
        return combined[:300]
    return user_message


def get_contextual_knowledge(user_message: str, history: list) -> tuple:
    """
    上下文感知的知识检索。
    返回 (知识内容, 是否使用了上下文增强)。

    策略：
    1. 先用原始消息检索（保留精确关键词匹配能力）
    2. 如果是追问且原始检索无结果，用上下文增强的查询再检索
    3. 两种结果合并去重返回
    """
    # 第一次：原始消息检索
    kb_original = get_relevant_knowledge(user_message)

    if kb_original:
        # 原始消息就能命中，直接返回
        return kb_original, False

    # 第二次：判断是否追问，如果是则用上下文增强查询
    if is_followup_question(user_message, history):
        enhanced_query = build_contextual_query(user_message, history)
        kb_enhanced = get_relevant_knowledge(enhanced_query)
        if kb_enhanced:
            return kb_enhanced, True

    return "", False


def extract_images_from_text(text: str) -> str:
    """
    从知识库原文中提取图片 Markdown 标签，返回拼接的图片字符串。
    用于在 LLM 回复后追加相关产品图片。
    自动按 URL 去重，避免同一图片多次显示。
    会过滤掉人物照片等不适合在产品/优势回答中展示的图片。
    """
    import re
    images = re.findall(r'!\[([^\]]*)\]\(([^)]+)\)', text)
    if not images:
        return ""
    # 人物照片黑名单（文件名关键词），这些图片只在特定话题下才展示
    PERSON_PHOTO_KEYWORDS = ["董事长", "创始人", "总经理", "总裁", "领导", "合照"]
    # 按 URL 去重，保留首次出现的 alt 文本
    seen_urls = set()
    unique_tags = []
    for alt, url in images:
        if url not in seen_urls:
            # 检查是否是人物照片（通过 alt 文本或 URL 文件名判断）
            is_person_photo = False
            for kw in PERSON_PHOTO_KEYWORDS:
                if kw in alt or kw in url:
                    is_person_photo = True
                    break
            if not is_person_photo:
                seen_urls.add(url)
                unique_tags.append(f"![{alt}]({url})")
    return "\n".join(unique_tags)


def should_show_map(user_message: str) -> bool:
    """检测用户是否在询问公司位置/地址"""
    msg = user_message.lower()
    return any(kw in msg for kw in LOCATION_KEYWORDS)


# 公司位置地图 HTML（高德地图嵌入）
AMAP_KEY = os.getenv("AMAP_KEY", "")
LOCATION_MAP_HTML = (
    '<div class="location-map-wrap">'
    f'<iframe src="https://m.amap.com/navi/?dest=113.4756,23.1857&destName=艾威航空科技&hideRouteIcon=1&key={AMAP_KEY}" '
    'frameborder="0" allowfullscreen loading="lazy"></iframe>'
    '</div>'
)


# 对话历史存储 - 使用SQLite持久化（通过database模块）

# 工作流等待状态存储：session_id -> {"workflow_id": ..., "engine": WorkflowEngine实例}
# 记录哪个 session 正在等待用户输入以继续工作流
from workflow import WorkflowEngine, WORKFLOW_TEMPLATES
workflow_sessions = {}

# CLARIFICATION_PATTERNS 和 SIMPLE_GREETINGS 已统一到 config.py，从那里导入

def get_simple_greeting(message: str) -> str:
    """检查是否是简单问候，返回预设回复。支持中英文问候。"""
    msg_lower = message.strip().lower()
    # 精确匹配（不限长度）— 中文
    if msg_lower in SIMPLE_GREETINGS:
        return SIMPLE_GREETINGS[msg_lower]
    # 精确匹配 — 英文
    if msg_lower in SIMPLE_GREETINGS_EN:
        return SIMPLE_GREETINGS_EN[msg_lower]
    # 包含匹配仅对短消息生效（≤6字），防止误触问候
    if len(msg_lower) <= 6:
        for key, reply in SIMPLE_GREETINGS.items():
            if key in msg_lower:
                return reply
    # 英文短语包含匹配
    for key, reply in SIMPLE_GREETINGS_EN.items():
        if key in msg_lower and len(msg_lower) <= 20:
            return reply
    return ""


def check_clarification_needed(user_message: str, history: list) -> str:
    """
    检查用户问题是否需要澄清
    返回需要澄清的问题，如果不需要则返回空字符串
    """
    # 如果已经在澄清过程中，不再追问
    if history and history[-1].get("role") == "assistant":
        last_reply = history[-1].get("content", "")
        if "您是指" in last_reply or "请问您想了解" in last_reply:
            return ""
    
    # 检查是否匹配多个知识领域
    matched_keys = set()
    for keyword, keys in CLARIFICATION_PATTERNS.items():
        if keyword in user_message:
            matched_keys.update(keys)
    
    # 如果匹配到多个领域，需要澄清
    if len(matched_keys) > 2:
        # 根据关键词生成澄清问题
        if "你们" in user_message or "公司" in user_message:
            return "您是指想了解我们公司的哪方面信息呢？比如：\n1. 公司介绍和主营业务\n2. 产品服务\n3. 联系方式\n4. 最新动态"
        elif "产品" in user_message:
            return "您想了解哪类产品呢？\n1. 航空电子产品（航行灯、着陆灯等）\n2. 增材制造/3D打印服务\n3. 航空供应链服务"
        elif "新闻" in user_message or "动态" in user_message:
            return "您想了解哪方面的新闻？\n1. 公司最新资讯\n2. 行业动态\n3. 党建活动"
    
    return ""


def _save_chat(session_id: str, role: str, content: str, source: str = "llm", device_id: str = "legacy"):
    """保存消息到数据库"""
    save_message(session_id, role, content, source, device_id)
    # 记录访问统计：聊天行为
    if role == "user":
        record_access(device_id=device_id, session_id=session_id, action="chat", detail=content[:200])
    elif role == "assistant" and source:
        record_access(device_id=device_id, session_id=session_id, action="source", detail=source)
    # 如果是第一条用户消息，自动设为session标题
    if role == "user":
        msgs = get_session_messages(session_id, limit=5)
        user_msgs = [m["content"] for m in msgs if m["role"] == "user"]
        if len(user_msgs) == 1:
            title = content[:20] + ("..." if len(content) > 20 else "")
            update_session_title(session_id, title)


def _summarize_conversation(messages: list) -> str:
    """
    调用 LLM 将一段对话历史总结成摘要（200字以内）。
    用于长对话场景，减少 token 消耗的同时保留上下文。
    """
    if not messages:
        return ""

    # 拼接对话内容
    conversation = ""
    for m in messages:
        role = "用户" if m["role"] == "user" else "AI"
        content = m["content"][:200]  # 截断过长内容，节省 token
        conversation += f"{role}：{content}\n"

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }

    prompt = f"""请将以下对话总结成一段简洁的摘要（200字以内），保留用户关心的核心话题和关键信息：

{conversation}

摘要要求：
1. 只保留关键话题和结论，去掉寒暄和重复
2. 如果用户在追问某个产品/功能，标注清楚
3. 如果有价格、联系方式等具体信息，必须保留
4. 用简洁的中文概括"""

    data = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.3,
        "max_tokens": 300
    }

    try:
        resp = requests.post(
            f"{BASE_URL}/chat/completions",
            headers=headers,
            json=data,
            timeout=(10, 30)
        )
        resp.raise_for_status()
        result = resp.json()
        summary = result["choices"][0]["message"]["content"].strip()
        return summary
    except Exception as e:
        logger.error(f"摘要生成失败: {e}", exc_info=True)
        # 降级：取最后几条消息的前50字拼接作为简易摘要
        fallback = []
        for m in messages[-3:]:
            role = "用户" if m["role"] == "user" else "AI"
            fallback.append(f"{role}：{m['content'][:50]}")
        return "；".join(fallback)


def _get_history(session_id: str) -> list:
    """
    从数据库获取对话历史，过滤掉不适合作为上下文的消息（工具/问候）。
    当对话超过 SUMMARY_THRESHOLD 轮时，自动将旧对话压缩成摘要，只保留最近几轮原文。
    """
    # 多取一些，确保有足够的消息用于摘要
    msgs = get_session_messages(session_id, limit=SUMMARY_THRESHOLD + 20)

    # 过滤掉工具回复、问候和简短的状态性消息，只保留有实际对话价值的
    SKIP_SOURCES = {"tool", "greeting", "workflow_error"}
    filtered = []
    for m in msgs:
        source = m.get("source", "llm")
        if source in SKIP_SOURCES:
            continue
        if source == "workflow_input" and len(m.get("content", "")) < 20:
            continue
        filtered.append({"role": m["role"], "content": m["content"]})

    # 对话轮数未超过阈值，直接返回
    if len(filtered) <= SUMMARY_THRESHOLD:
        return filtered

    # 对话超过阈值，启用摘要压缩
    old_messages = filtered[:-SUMMARY_RECENT_TURNS * 2]  # 旧消息（要总结的）
    recent_messages = filtered[-SUMMARY_RECENT_TURNS * 2:]  # 最近几轮（保留原文）

    # 检查缓存：如果摘要已存在且消息数量没变太多，直接用缓存
    cache = SUMMARY_CACHE.get(session_id)
    if cache and abs(cache.get("turn_count", 0) - len(filtered)) < 5:
        # 摘要还有效，直接用
        return [{"role": "system", "content": f"[对话摘要] {cache['summary']}"}] + recent_messages

    # 生成新摘要
    summary = _summarize_conversation(old_messages)
    if summary:
        SUMMARY_CACHE[session_id] = {
            "summary": summary,
            "turn_count": len(filtered)
        }
        return [{"role": "system", "content": f"[对话摘要] {summary}"}] + recent_messages

    # 摘要生成失败，降级返回最近几轮
    return recent_messages


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    """
    基础聊天接口（智能搜索 + 上下文记忆 + 工具调用）
    """
    user_message = request.message
    session_id = request.session_id or "default"
    device_id = request.device_id or "legacy"

    # 速率限制检查
    if not check_rate_limit(device_id):
        raise HTTPException(
            status_code=429,
            detail=f"请求太频繁，请{60}秒后再试"
        )

    # 1. 获取对话历史（从数据库）
    history = _get_history(session_id)
    
    # 2. 工具检测优先（天气、物流、计算、IP等）— 不被问候拦截
    need_tool, tool_result = detect_tool_use(user_message)
    if need_tool:
        reply = tool_result
        source = "tool"
        _save_chat(session_id, "user", user_message, source, device_id)
        _save_chat(session_id, "assistant", reply, source, device_id)
        return ChatResponse(reply=reply, source=source)
    
    # 3. 简单问候快速回复（不走LLM，提升速度）
    greeting_reply = get_simple_greeting(user_message)
    if greeting_reply:
        _save_chat(session_id, "user", user_message, "greeting", device_id)
        _save_chat(session_id, "assistant", greeting_reply, "greeting", device_id)
        return ChatResponse(reply=greeting_reply, source="greeting")
    
    # 4. 【工作流处理】先检查是否有等待输入的工作流，再检测新工作流
    # 4a. 如果当前 session 正在等待工作流输入，把用户消息传进去继续执行
    if session_id in workflow_sessions:
        wf_state = workflow_sessions[session_id]
        wf_id = wf_state["workflow_id"]
        wf_engine = wf_state["engine"]
        wf_name = WORKFLOW_TEMPLATES.get(wf_id, {}).get("name", wf_id)
        
        # 把用户输入传给工作流继续执行
        result = wf_engine.execute_workflow(wf_id, user_message)
        
        if result.get("status") == "completed":
            # 工作流完成，清除等待状态
            del workflow_sessions[session_id]
            reply = f"【{wf_name}】\n\n{result.get('result', '')}"
            source = "workflow"
        elif result.get("status") == "waiting_input":
            # 还需要更多输入，保持等待状态
            workflow_sessions[session_id] = {"workflow_id": wf_id, "engine": wf_engine}
            reply = f"【{wf_name}】\n\n{result.get('prompt', '')}"
            source = "workflow_input"
        else:
            del workflow_sessions[session_id]
            reply = f"工作流执行失败：{result.get('result', '未知错误')}"
            source = "workflow_error"
        
        history.append({"role": "user", "content": user_message})
        history.append({"role": "assistant", "content": reply})
        _save_chat(session_id, "user", user_message, source, device_id)
        _save_chat(session_id, "assistant", reply, source, device_id)
        return ChatResponse(reply=reply, source=source)
    
    # 4b. 检测是否启动新工作流
    is_workflow, workflow_id, workflow_name = detect_workflow_request(user_message)
    if is_workflow:
        # 每个 session 使用独立的工作流引擎（避免状态混乱）
        wf_engine = WorkflowEngine()
        result = wf_engine.execute_workflow(workflow_id)
        
        if result.get("status") == "completed":
            reply = f"【{workflow_name}】\n\n{result.get('result', '')}"
            source = "workflow"
        elif result.get("status") == "waiting_input":
            # 保存等待状态，等用户下一条消息
            workflow_sessions[session_id] = {"workflow_id": workflow_id, "engine": wf_engine}
            reply = f"【{workflow_name}】\n\n{result.get('prompt', '')}"
            source = "workflow_input"
        else:
            reply = f"工作流执行失败：{result.get('result', '未知错误')}"
            source = "workflow_error"
        
        _save_chat(session_id, "user", user_message, source, device_id)
        _save_chat(session_id, "assistant", reply, source, device_id)
        return ChatResponse(reply=reply, source=source)
    
    # 4. 智能获取相关知识（上下文增强）
    kb_answer, used_context = get_contextual_knowledge(user_message, history)
    
    # 5. 检查问题是否模糊，需要澄清
    clarification = check_clarification_needed(user_message, history)
    if clarification:
        reply = clarification
        source = "clarify"
        _save_chat(session_id, "user", user_message, source, device_id)
        _save_chat(session_id, "assistant", reply, source, device_id)
        return ChatResponse(reply=reply, source=source)
    
    # 5.5 多Agent协作：判断是否需要多Agent处理
    agent_result = orchestrator.run(user_message, history)
    if agent_result:
        reply = agent_result["reply"]
        source = f"agent:{agent_result.get('agent', 'unknown')}"
        _save_chat(session_id, "user", user_message, source, device_id)
        _save_chat(session_id, "assistant", reply, source, device_id)
        return ChatResponse(reply=reply, source=source)
    
    # 6. 知识库匹配 → 让 LLM 基于参考资料生成自然回答
    if kb_answer:
        try:
            reply = call_llm_with_context(user_message, kb_answer, history)
            source = "kb"
        except Exception as e:
            # LLM 调用失败时降级返回原文
            reply = kb_answer
            source = "kb"
        # 追加位置地图（仅当用户询问公司位置时，地图优先，不追加无关图片）
        if should_show_map(user_message):
            reply = reply + "\n\n" + LOCATION_MAP_HTML
        else:
            # 非位置查询才追加知识库中的图片
            img_tags = extract_images_from_text(kb_answer)
            if img_tags:
                reply = reply + "\n\n" + img_tags
    else:
        # 没有知识库内容时，直接调用大模型
        try:
            reply = call_llm_with_context(user_message, "", history)
            source = "llm"
        except requests.exceptions.Timeout:
            reply = "AI 服务响应超时，请稍后再试。"
            source = "error"
        except requests.exceptions.ConnectionError:
            reply = "无法连接到 AI 服务，请检查网络或联系管理员。"
            source = "error"
        except Exception as e:
            reply = "抱歉，AI 处理过程中出现异常，请稍后再试。"
            source = "error"
    
    # 6. 保存对话历史
    _save_chat(session_id, "user", user_message, source, device_id)
    _save_chat(session_id, "assistant", reply, source, device_id)
    
    return ChatResponse(reply=reply, source=source)


# ==================== SSE 流式聊天接口 ====================

@app.post("/chat/stream")
async def chat_stream(request: ChatRequest):
    """
    SSE 流式聊天接口（仅对 LLM 回复做流式输出）
    问候/工具调用/工作流/知识库仍走即时返回
    """
    user_message = request.message
    session_id = request.session_id or "default"
    device_id = request.device_id or "legacy"

    # 速率限制检查
    if not check_rate_limit(device_id):
        raise HTTPException(
            status_code=429,
            detail=f"请求太频繁，请{60}秒后再试"
        )

    # 1. 工具检测优先（天气、物流、计算、IP等）— 不被问候拦截
    need_tool, tool_result = detect_tool_use(user_message)
    if need_tool:
        reply = tool_result
        source = "tool"
        _save_chat(session_id, "user", user_message, source, device_id)
        _save_chat(session_id, "assistant", reply, source, device_id)

        async def instant_response():
            yield f"data: {json.dumps({'done': True, 'reply': reply, 'source': 'tool'}, ensure_ascii=False)}\n\n"

        return StreamingResponse(instant_response(), media_type="text/event-stream; charset=utf-8")

    # 2. 简单问候 → 即时完成
    greeting_reply = get_simple_greeting(user_message)
    if greeting_reply:
        _save_chat(session_id, "user", user_message, "greeting", device_id)
        _save_chat(session_id, "assistant", greeting_reply, "greeting", device_id)

        async def instant_response():
            yield f"data: {json.dumps({'done': True, 'reply': greeting_reply, 'source': 'greeting'}, ensure_ascii=False)}\n\n"

        return StreamingResponse(instant_response(), media_type="text/event-stream; charset=utf-8")

    # 3. 工作流处理（与原 /chat 逻辑完全一致）
    history = _get_history(session_id)

    if session_id in workflow_sessions:
        wf_state = workflow_sessions[session_id]
        wf_id = wf_state["workflow_id"]
        wf_engine = wf_state["engine"]
        wf_name = WORKFLOW_TEMPLATES.get(wf_id, {}).get("name", wf_id)
        result = wf_engine.execute_workflow(wf_id, user_message)

        if result.get("status") == "completed":
            del workflow_sessions[session_id]
            reply = f"【{wf_name}】\n\n{result.get('result', '')}"
            source = "workflow"
        elif result.get("status") == "waiting_input":
            workflow_sessions[session_id] = {"workflow_id": wf_id, "engine": wf_engine}
            reply = f"【{wf_name}】\n\n{result.get('prompt', '')}"
            source = "workflow_input"
        else:
            del workflow_sessions[session_id]
            reply = f"工作流执行失败：{result.get('result', '未知错误')}"
            source = "workflow_error"

        _save_chat(session_id, "user", user_message, source, device_id)
        _save_chat(session_id, "assistant", reply, source, device_id)

        async def instant_response():
            yield f"data: {json.dumps({'done': True, 'reply': reply, 'source': source}, ensure_ascii=False)}\n\n"

        return StreamingResponse(instant_response(), media_type="text/event-stream; charset=utf-8")

    is_workflow, workflow_id, workflow_name = detect_workflow_request(user_message)
    if is_workflow:
        wf_engine = WorkflowEngine()
        result = wf_engine.execute_workflow(workflow_id)

        if result.get("status") == "completed":
            reply = f"【{workflow_name}】\n\n{result.get('result', '')}"
            source = "workflow"
        elif result.get("status") == "waiting_input":
            workflow_sessions[session_id] = {"workflow_id": workflow_id, "engine": wf_engine}
            reply = f"【{workflow_name}】\n\n{result.get('prompt', '')}"
            source = "workflow_input"
        else:
            reply = f"工作流执行失败：{result.get('result', '未知错误')}"
            source = "workflow_error"

        _save_chat(session_id, "user", user_message, source, device_id)
        _save_chat(session_id, "assistant", reply, source, device_id)

        async def instant_response():
            yield f"data: {json.dumps({'done': True, 'reply': reply, 'source': source}, ensure_ascii=False)}\n\n"

        return StreamingResponse(instant_response(), media_type="text/event-stream; charset=utf-8")

    # 4. 澄清问题 → 即时完成
    clarification = check_clarification_needed(user_message, history)
    if clarification:
        reply = clarification
        source = "clarify"
        _save_chat(session_id, "user", user_message, source, device_id)
        _save_chat(session_id, "assistant", reply, source, device_id)

        async def instant_response():
            yield f"data: {json.dumps({'done': True, 'reply': reply, 'source': 'clarify'}, ensure_ascii=False)}\n\n"

        return StreamingResponse(instant_response(), media_type="text/event-stream; charset=utf-8")
    
    # 4.5 多Agent协作：判断是否需要多Agent处理
    agent_result = orchestrator.run(user_message, history)
    if agent_result:
        reply = agent_result["reply"]
        source = f"agent:{agent_result.get('agent', 'unknown')}"
        _save_chat(session_id, "user", user_message, source, device_id)
        _save_chat(session_id, "assistant", reply, source, device_id)

        async def instant_response():
            yield f"data: {json.dumps({'done': True, 'reply': reply, 'source': source}, ensure_ascii=False)}\n\n"

        return StreamingResponse(instant_response(), media_type="text/event-stream; charset=utf-8")
    
    # 5. 知识库匹配 → 上下文增强检索
    kb_answer, used_context = get_contextual_knowledge(user_message, history)
    kb_context = kb_answer if kb_answer else ""

    # 6. LLM 流式回复 ← 真正的SSE流！
    source = "kb" if kb_context else "llm"
    _save_chat(session_id, "user", user_message, source, device_id)

    async def stream_llm_response():
        """调用 SiliconFlow streaming API，逐token推送（使用 requests 流式模式）"""
        headers = {
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json"
        }

        system_prompt = """你是一个专业的AI数字员工，代表广州市艾威航空科技股份有限公司回答用户问题。

请遵循以下规则：
1. 只回答与公司相关的问题
2. 使用提供的信息回答问题，不要编造
3. 如果信息不足，礼貌地告知用户
4. 保持专业、友好的态度
5. 回答必须通顺流畅，不要出现乱码、重复文字或奇怪符号
6. 不要添加参考信息中没有的内容
7. 【语言规则】如果用户用英文提问，必须用英文回答；如果用户用中文提问，用中文回答。不要在英文回答中夹杂中文，也不要在中文回答中夹杂英文（专业术语除外）
8. 【重要】仔细阅读对话历史，理解上下文。用户可能使用代词（"这个"、"那个"、"第一个"）或省略式提问（"多少钱"、"在哪"），你需要根据前文判断用户实际在问什么
9. 每个句子只写一次，绝对不要重复
10. 不要出现"D"、"�"等无意义字符或乱码
11. 回答控制在200字以内，简明扼要
12. 如果用户是在追问上文话题，直接回答追问内容，不要重复之前已说过的话"""

        # 如果有知识库上下文，注入到 system_prompt 中
        if kb_context:
            system_prompt += f"\n\n[参考信息]\n{kb_context}"

        messages = [{"role": "system", "content": system_prompt}]
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": user_message})

        data = {
            "model": MODEL,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 1000,
            "stream": True
        }

        full_reply = ""

        try:
            resp = requests.post(
                f"{BASE_URL}/chat/completions",
                headers=headers, json=data, stream=True, timeout=(10, 120)  # 连接超时10s，流式读取超时120s
            )
            # 检查 HTTP 状态码
            if resp.status_code != 200:
                error_detail = ""
                try:
                    error_detail = resp.text[:200]
                except:
                    pass
                if resp.status_code == 429:
                    error_msg = "AI 服务当前繁忙（请求过多），请稍后再试。"
                elif resp.status_code == 401:
                    error_msg = "AI 服务认证失败，请联系管理员检查 API Key。"
                elif resp.status_code >= 500:
                    error_msg = "AI 服务暂时不可用，请稍后再试。"
                else:
                    error_msg = f"AI 服务返回错误（{resp.status_code}），请稍后再试。"
                full_reply = error_msg
                yield f"data: {json.dumps({'done': False, 'token': error_msg, 'error': True}, ensure_ascii=False)}\n\n"
            else:
                # 用 iter_content 读原始字节，手动按 utf-8 解码（避免 iter_lines 的编码问题）
                raw_buffer = b""
                for chunk in resp.iter_content(chunk_size=4096):
                    if not chunk:
                        continue
                    raw_buffer += chunk
                    # 按换行符切分（只处理完整行）
                    while b"\n" in raw_buffer:
                        line_bytes, raw_buffer = raw_buffer.split(b"\n", 1)
                        line = line_bytes.decode("utf-8", errors="replace").strip()
                        if not line or not line.startswith("data: "):
                            continue
                        data_str = line[6:]
                        if data_str.strip() == "[DONE]":
                            break
                        try:
                            chunk_json = json.loads(data_str)
                            delta = chunk_json.get("choices", [{}])[0].get("delta", {})
                            content_piece = delta.get("content", "")
                            if content_piece:
                                full_reply += content_piece
                                yield f"data: {json.dumps({'done': False, 'token': content_piece}, ensure_ascii=False)}\n\n"
                        except json.JSONDecodeError:
                            continue

        except requests.exceptions.Timeout:
            error_msg = "AI 服务响应超时，请稍后再试。"
            full_reply = error_msg
            yield f"data: {json.dumps({'done': False, 'token': error_msg, 'error': True}, ensure_ascii=False)}\n\n"
        except requests.exceptions.ConnectionError:
            error_msg = "无法连接到 AI 服务，请检查网络或联系管理员。"
            full_reply = error_msg
            yield f"data: {json.dumps({'done': False, 'token': error_msg, 'error': True}, ensure_ascii=False)}\n\n"
        except Exception as e:
            error_msg = "抱歉，AI 处理过程中出现异常，请稍后再试。"
            full_reply = error_msg
            yield f"data: {json.dumps({'done': False, 'token': error_msg, 'error': True}, ensure_ascii=False)}\n\n"

        # 清理乱码
        full_reply = clean_llm_response(full_reply)

        # 追加位置地图（仅当用户询问公司位置时，地图优先，不追加无关图片）
        if should_show_map(user_message):
            full_reply = full_reply + "\n\n" + LOCATION_MAP_HTML
        elif kb_context:
            # 非位置查询才追加知识库中的图片
            img_tags = extract_images_from_text(kb_context)
            if img_tags:
                full_reply = full_reply + "\n\n" + img_tags

        # 保存完整回复
        _save_chat(session_id, "assistant", full_reply, source, device_id)

        # 发送完成信号
        yield f"data: {json.dumps({'done': True, 'reply': full_reply, 'source': source}, ensure_ascii=False)}\n\n"

    return StreamingResponse(stream_llm_response(), media_type="text/event-stream; charset=utf-8")


def call_llm(user_message: str, context: str = "") -> str:
    """
    调用 SiliconFlow API（单轮对话）
    """
    return call_llm_with_context(user_message, context, [])


def call_llm_with_context(user_message: str, context: str = "", history: list = None) -> str:
    """
    调用 SiliconFlow API（支持上下文）
    """
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    
    # 构建提示词
    system_prompt = """你是一个专业的AI数字员工，代表广州市艾威航空科技股份有限公司（Aiwei Aviation Technology）回答用户问题。

请遵循以下规则：
1. 只回答与公司相关的问题
2. 使用提供的信息回答问题，不要编造
3. 如果信息不足，礼貌地告知用户
4. 保持专业、友好的态度
5. 回答必须通顺流畅，不要出现乱码、重复文字或奇怪符号
6. 不要添加参考信息中没有的内容
7. 【语言规则】如果用户用英文提问，必须用英文回答；如果用户用中文提问，用中文回答。不要在英文回答中夹杂中文，也不要在中文回答中夹杂英文（专业术语除外）
8. 【重要】仔细阅读对话历史，理解上下文。用户可能使用代词（"这个"、"那个"、"第一个"）或省略式提问（"多少钱"、"在哪"），你需要根据前文判断用户实际在问什么
9. 每个句子只写一次，绝对不要重复
10. 不要出现"D"、"�"等无意义字符或乱码
11. 回答控制在200字以内，简明扼要
12. 如果用户是在追问上文话题，直接回答追问内容，不要重复之前已说过的话
"""
    
    if context:
        system_prompt += f"\n\n[参考信息]\n{context}"
    
    # 构建消息列表
    messages = [{"role": "system", "content": system_prompt}]
    
    # 添加历史对话
    if history:
        messages.extend(history)
    
    # 添加当前用户消息
    messages.append({"role": "user", "content": user_message})
    
    data = {
        "model": MODEL,
        "messages": messages,
        "temperature": 0.7,
        "max_tokens": 1000
    }
    
    response = requests.post(
        f"{BASE_URL}/chat/completions",
        headers=headers,
        json=data,
        timeout=(10, 60)  # 连接超时10s，读取超时60s
    )
    
    response.raise_for_status()
    result = response.json()
    
    content = result["choices"][0]["message"]["content"]
    
    return clean_llm_response(content)


@app.get("/knowledge")
def get_knowledge():
    """查看当前知识库"""
    kb = get_all_documents()
    return {
        "count": len(kb),
        "knowledge_base": kb
    }


@app.post("/knowledge/add")
def add_knowledge_api(key: str, value: str):
    """添加知识到向量知识库"""
    success = add_document(key, value, {"source": "api"})
    if success:
        return {"status": "success", "key": key}
    else:
        raise HTTPException(status_code=500, detail="添加知识失败")


@app.delete("/knowledge/{key}")
def delete_knowledge_api(key: str):
    """删除知识"""
    success = delete_document(key)
    if success:
        return {"status": "success", "key": key}
    else:
        raise HTTPException(status_code=500, detail="删除知识失败")


@app.get("/tools")
def get_tools():
    """获取可用工具列表"""
    tools = []
    for name, tool in tool_manager.tools.items():
        tools.append({
            "name": name,
            "description": tool["description"]
        })
    return {
        "count": len(tools),
        "tools": tools
    }


@app.post("/tools/execute")
def execute_tool_api(tool_name: str, params: dict):
    """手动执行工具"""
    result = tool_manager.execute(tool_name, **params)
    return {
        "tool": tool_name,
        "params": params,
        "result": result
    }


# ==================== 多Agent协作接口 ====================

@app.get("/agents")
def list_agents():
    """获取所有可用的专业 Agent 列表"""
    from agents.orchestrator import AGENT_REGISTRY
    agents = []
    for name, agent_class in AGENT_REGISTRY.items():
        agent = agent_class()
        agents.append({
            "name": name,
            "description": agent.description,
            "capabilities": agent.system_prompt[:100] + "..."
        })
    return {
        "count": len(agents),
        "agents": agents,
        "summary_agent": {
            "name": "summary",
            "description": "汇总多个 Agent 的回复，生成连贯的最终回答"
        }
    }


@app.post("/agents/classify")
def classify_message(message: str):
    """测试意图分类（调试用）"""
    from agents.router import classify_intent, should_use_multi_agent
    main_intent, all_intents, confidence = classify_intent(message)
    is_multi = should_use_multi_agent(message)
    return {
        "message": message,
        "main_intent": main_intent,
        "all_intents": all_intents,
        "confidence": confidence,
        "use_multi_agent": is_multi
    }


# ==================== 文档上传与解析接口 ====================

# 导入文档解析模块
from document_parser import parse_document, split_into_chunks, get_document_info, is_supported, SUPPORTED_TYPES

# 上传文件保存目录
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)


@app.post("/document/upload")
async def upload_document(file: UploadFile = File(...), auto_add: bool = True):
    """
    上传并解析文档
    auto_add: 是否自动将解析内容添加到知识库
    """
    # 检查文件类型
    if not is_supported(file.filename):
        supported = ", ".join(SUPPORTED_TYPES.values())
        raise HTTPException(
            status_code=400, 
            detail=f"不支持的文件格式。支持的格式：{supported}"
        )
    
    # 保存上传的文件
    file_path = UPLOAD_DIR / file.filename
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件保存失败：{str(e)}")
    finally:
        file.file.close()
    
    # 获取文件信息
    doc_info = get_document_info(str(file_path))
    
    # 解析文档内容
    parse_result = parse_document(str(file_path))
    
    if not parse_result["success"]:
        # 解析失败，删除上传的文件
        file_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=parse_result["error"])
    
    content = parse_result["content"]
    
    # 如果内容太长，分割成小块
    chunks = split_into_chunks(content, chunk_size=800, overlap=50)
    
    # 添加到知识库
    added_keys = []
    if auto_add and chunks:
        base_key = Path(file.filename).stem
        for i, chunk in enumerate(chunks):
            key = f"{base_key}_{i+1}"
            metadata = {
                "source": "document_upload",
                "filename": file.filename,
                "chunk_index": i + 1,
                "total_chunks": len(chunks)
            }
            if add_document(key, chunk, metadata):
                added_keys.append(key)
    
    return {
        "status": "success",
        "filename": file.filename,
        "file_info": doc_info,
        "content_length": len(content),
        "chunks_count": len(chunks),
        "added_to_kb": len(added_keys),
        "keys": added_keys[:5],  # 只显示前5个key
        "preview": content[:500] + "..." if len(content) > 500 else content
    }


@app.get("/document/supported")
def get_supported_formats():
    """获取支持的文档格式"""
    return {
        "supported_formats": SUPPORTED_TYPES
    }


@app.post("/document/parse")
async def parse_uploaded_document(file: UploadFile = File(...)):
    """
    仅解析文档，不添加到知识库
    """
    # 临时保存文件
    temp_path = UPLOAD_DIR / f"temp_{file.filename}"
    try:
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件保存失败：{str(e)}")
    finally:
        file.file.close()
    
    # 解析文档
    result = parse_document(str(temp_path))
    
    # 删除临时文件
    temp_path.unlink(missing_ok=True)
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return {
        "status": "success",
        "filename": file.filename,
        "content_length": len(result["content"]),
        "content": result["content"][:2000] + "..." if len(result["content"]) > 2000 else result["content"]
    }


# ==================== 知识库管理后台 API ====================

class KnowledgeItem(BaseModel):
    """知识库条目模型"""
    key: str
    content: str
    category: str = "general"


class KnowledgeUpdateRequest(BaseModel):
    """更新知识请求"""
    content: str
    category: str = "general"


@app.get("/admin/knowledge")
def list_knowledge_items(category: str = None, search: str = None, _token: str = Depends(verify_admin_token)):
    """
    获取知识库列表（支持分类筛选和搜索）
    """
    try:
        all_docs = get_all_documents()
        items = []
        
        for doc_id, content in all_docs.items():
            # 简单解析分类（从ID前缀或内容判断）
            doc_category = "general"
            if "_" in doc_id:
                doc_category = doc_id.split("_")[0]
            
            item = {
                "id": doc_id,
                "key": doc_id,
                "content": content[:200] + "..." if len(content) > 200 else content,
                "full_content": content,
                "category": doc_category,
                "length": len(content)
            }
            
            # 分类筛选
            if category and doc_category != category:
                continue
            
            # 搜索筛选
            if search and search.lower() not in content.lower():
                continue
            
            items.append(item)
        
        return {
            "status": "success",
            "total": len(items),
            "items": items
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取知识库失败：{str(e)}")


@app.get("/admin/knowledge/categories")
def get_knowledge_categories(_token: str = Depends(verify_admin_token)):
    """获取所有知识分类"""
    try:
        all_docs = get_all_documents()
        categories = set()
        
        for doc_id in all_docs.keys():
            if "_" in doc_id:
                categories.add(doc_id.split("_")[0])
            else:
                categories.add("general")
        
        return {
            "status": "success",
            "categories": sorted(list(categories))
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取分类失败：{str(e)}")


@app.post("/admin/knowledge")
def add_knowledge_item(item: KnowledgeItem, _token: str = Depends(verify_admin_token)):
    """
    添加新知识条目
    """
    try:
        # 检查是否已存在
        all_docs = get_all_documents()
        if item.key in all_docs:
            raise HTTPException(status_code=400, detail=f"知识条目 '{item.key}' 已存在")
        
        # 添加到向量库
        metadata = {"category": item.category, "source": "admin"}
        success = add_document(item.key, item.content, metadata)
        
        if success:
            return {
                "status": "success",
                "message": f"知识条目 '{item.key}' 添加成功",
                "key": item.key
            }
        else:
            raise HTTPException(status_code=500, detail="添加到向量库失败")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"添加失败：{str(e)}")


@app.put("/admin/knowledge/{key}")
def update_knowledge_item(key: str, request: KnowledgeUpdateRequest, _token: str = Depends(verify_admin_token)):
    """
    更新知识条目（先删除再添加）
    """
    try:
        # 检查是否存在
        all_docs = get_all_documents()
        if key not in all_docs:
            raise HTTPException(status_code=404, detail=f"知识条目 '{key}' 不存在")
        
        # 删除旧条目
        delete_document(key)
        
        # 添加新内容
        metadata = {"category": request.category, "source": "admin", "updated": True}
        success = add_document(key, request.content, metadata)
        
        if success:
            return {
                "status": "success",
                "message": f"知识条目 '{key}' 更新成功",
                "key": key
            }
        else:
            raise HTTPException(status_code=500, detail="更新向量库失败")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新失败：{str(e)}")


@app.delete("/admin/knowledge/{key}")
def delete_knowledge_item(key: str, _token: str = Depends(verify_admin_token)):
    """
    删除知识条目
    """
    try:
        # 检查是否存在
        all_docs = get_all_documents()
        if key not in all_docs:
            raise HTTPException(status_code=404, detail=f"知识条目 '{key}' 不存在")
        
        # 删除
        success = delete_document(key)
        
        if success:
            return {
                "status": "success",
                "message": f"知识条目 '{key}' 删除成功"
            }
        else:
            raise HTTPException(status_code=500, detail="删除失败")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除失败：{str(e)}")


@app.get("/admin/knowledge/deduplicate/scan")
def scan_duplicate_knowledge(_token: str = Depends(verify_admin_token)):
    """
    扫描知识库中内容完全相同的重复条目，返回重复组列表（不删除）。
    每组保留 key 字典序最小的条目作为"保留项"，其余为"待删除项"。
    """
    try:
        all_docs = get_all_documents()
        # 按内容归组
        content_map: dict = {}
        for key, content in all_docs.items():
            # 标准化内容：去首尾空白后比对
            normalized = content.strip()
            if normalized not in content_map:
                content_map[normalized] = []
            content_map[normalized].append(key)

        # 只保留有重复的组
        duplicate_groups = []
        total_duplicates = 0
        for content_norm, keys in content_map.items():
            if len(keys) > 1:
                keys_sorted = sorted(keys)
                keep = keys_sorted[0]
                to_delete = keys_sorted[1:]
                total_duplicates += len(to_delete)
                duplicate_groups.append({
                    "keep": keep,
                    "duplicates": to_delete,
                    "content_preview": content_norm[:100] + ("..." if len(content_norm) > 100 else ""),
                    "count": len(keys)
                })

        return {
            "status": "success",
            "duplicate_groups": len(duplicate_groups),
            "total_duplicates": total_duplicates,
            "groups": duplicate_groups
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"扫描失败：{str(e)}")


@app.post("/admin/knowledge/deduplicate/clean")
def clean_duplicate_knowledge(_token: str = Depends(verify_admin_token)):
    """
    自动清理知识库中内容完全相同的重复条目。
    每组仅保留 key 字典序最小的条目，删除其余重复项。
    返回删除列表和保留列表。
    """
    try:
        all_docs = get_all_documents()
        content_map: dict = {}
        for key, content in all_docs.items():
            normalized = content.strip()
            if normalized not in content_map:
                content_map[normalized] = []
            content_map[normalized].append(key)

        deleted_keys = []
        kept_keys = []
        for content_norm, keys in content_map.items():
            if len(keys) > 1:
                keys_sorted = sorted(keys)
                kept_keys.append(keys_sorted[0])
                for dup_key in keys_sorted[1:]:
                    delete_document(dup_key)
                    deleted_keys.append(dup_key)

        return {
            "status": "success",
            "deleted_count": len(deleted_keys),
            "deleted_keys": deleted_keys,
            "message": f"已清理 {len(deleted_keys)} 条重复数据，保留了 {len(kept_keys)} 个唯一条目"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"清理失败：{str(e)}")


@app.get("/admin/knowledge/{key}")
def get_knowledge_item(key: str, _token: str = Depends(verify_admin_token)):
    """
    获取单个知识条目详情
    """
    try:
        all_docs = get_all_documents()
        if key not in all_docs:
            raise HTTPException(status_code=404, detail=f"知识条目 '{key}' 不存在")
        
        content = all_docs[key]
        category = key.split("_")[0] if "_" in key else "general"
        
        return {
            "status": "success",
            "key": key,
            "content": content,
            "category": category,
            "length": len(content)
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取失败：{str(e)}")


# ==================== 对话Session管理 API ====================

@app.get("/sessions")
def list_sessions(device_id: str = "", show_all: bool = False):
    """获取对话session列表
    - device_id: 普通用户只看自己的会话（前端传 device_id）
    - show_all: 管理员看所有人的会话（传 admin token 时自动启用）
    """
    # 如果传了 admin token，自动启用 show_all
    return {"status": "success", "sessions": get_all_sessions(device_id=device_id or None, show_all=show_all)}


@app.get("/sessions/{session_id}/messages")
def get_session_history(session_id: str):
    """获取某个session的对话历史（无需认证）"""
    messages = get_session_messages(session_id, limit=50)
    return {"status": "success", "messages": messages}


@app.delete("/sessions/{session_id}")
def remove_session(session_id: str, _token: str = Depends(verify_admin_token)):
    """删除一个对话session（需要管理员认证）"""
    if session_id == "default":
        raise HTTPException(status_code=400, detail="不能删除默认会话")
    
    # 清除工作流等待状态
    if session_id in workflow_sessions:
        del workflow_sessions[session_id]
    
    success = delete_session(session_id)
    if success:
        return {"status": "success", "message": "对话已删除"}
    else:
        raise HTTPException(status_code=500, detail="删除失败")


@app.post("/sessions/{session_id}/clear")
def clear_session(session_id: str):
    """清空当前对话的消息，保留session"""
    # 清除工作流等待状态
    if session_id in workflow_sessions:
        del workflow_sessions[session_id]
    
    success = clear_session_messages(session_id)
    if success:
        return {"status": "success", "message": "对话已清空"}
    else:
        raise HTTPException(status_code=500, detail="清空失败")


@app.post("/sessions/{session_id}/rename")
def rename_session(session_id: str, title: str, _token: str = Depends(verify_admin_token)):
    """重命名对话标题"""
    success = update_session_title(session_id, title)
    if success:
        return {"status": "success", "title": title}
    else:
        raise HTTPException(status_code=500, detail="重命名失败")


class BatchDeleteRequest(BaseModel):
    session_ids: List[str]

@app.post("/sessions/batch_delete")
def batch_delete_sessions(req: BatchDeleteRequest):
    """批量删除多个对话session"""
    deleted = 0
    failed = 0
    for sid in req.session_ids:
        if sid == 'default':
            failed += 1
            continue
        # 清除工作流等待状态
        if sid in workflow_sessions:
            del workflow_sessions[sid]
        if delete_session(sid):
            deleted += 1
        else:
            failed += 1
    return {"status": "success", "deleted": deleted, "failed": failed}


# ==================== 文档生成 API ====================

class GeneratePPTRequest(BaseModel):
    title: str          # PPT主题/标题
    content: str        # 详细内容描述

class GenerateDocxRequest(BaseModel):
    title: str          # 文档标题
    content: str        # 详细内容

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")

@app.post("/generate/ppt")
def generate_ppt_api(req: GeneratePPTRequest):
    """生成 PPT 演示文稿"""
    from doc_generator import generate_ppt
    result = generate_ppt(req.title, req.content, OUTPUT_DIR)
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["message"])
    return result

@app.post("/generate/docx")
def generate_docx_api(req: GenerateDocxRequest):
    """生成 Word 文档"""
    from doc_generator import generate_docx
    result = generate_docx(req.title, req.content, OUTPUT_DIR)
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result["message"])
    return result

@app.get("/generate/download/{filename}")
def download_generated_file(filename: str):
    """下载生成的文档文件"""
    from fastapi.responses import FileResponse
    filepath = os.path.join(OUTPUT_DIR, filename)
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="文件不存在")
    # 根据扩展名设置 media type
    ext = filename.rsplit('.', 1)[-1].lower()
    media_type = "application/vnd.openxmlformats-officedocument.presentationml.presentation" if ext == "pptx" else \
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return FileResponse(filepath, filename=filename, media_type=media_type)


# ==================== 知识库批量导入 API ====================

@app.post("/document/batch_upload")
async def batch_upload_documents(folder_path: str = "", _token: str = Depends(verify_admin_token)):
    """
    批量导入文件夹中的所有PDF/Word文档
    folder_path: 服务器上的文件夹路径
    """
    if not folder_path:
        raise HTTPException(status_code=400, detail="请提供文件夹路径")
    
    folder = Path(folder_path)
    if not folder.exists() or not folder.is_dir():
        raise HTTPException(status_code=400, detail=f"文件夹不存在：{folder_path}")
    
    results = {"success": [], "failed": [], "skipped": []}
    
    # 支持的扩展名
    supported_exts = {".pdf", ".docx", ".doc"}
    
    for file_path in folder.iterdir():
        if file_path.is_file() and file_path.suffix.lower() in supported_exts:
            filename = file_path.name
            
            try:
                # 解析文档
                parse_result = parse_document(str(file_path))
                
                if not parse_result["success"]:
                    results["failed"].append({"file": filename, "error": parse_result["error"]})
                    continue
                
                content = parse_result["content"]
                chunks = split_into_chunks(content, chunk_size=800, overlap=50)
                
                # 添加到知识库
                added = 0
                base_key = file_path.stem
                for i, chunk in enumerate(chunks):
                    key = f"{base_key}_{i+1}"
                    metadata = {
                        "source": "batch_upload",
                        "filename": filename,
                        "chunk_index": i + 1,
                        "total_chunks": len(chunks)
                    }
                    if add_document(key, chunk, metadata):
                        added += 1
                
                results["success"].append({
                    "file": filename, 
                    "chunks": added,
                    "preview": content[:100] + "..." if len(content) > 100 else content
                })
            except Exception as e:
                results["failed"].append({"file": filename, "error": str(e)})
        else:
            if file_path.is_file():
                results["skipped"].append({"file": filename, "reason": "不支持的格式"})
    
    return {
        "status": "success",
        "total": len(results["success"]) + len(results["failed"]),
        "success_count": len(results["success"]),
        "failed_count": len(results["failed"]),
        "results": results
    }


# ==================== 访问统计 API ====================

class VisitRecord(BaseModel):
    """页面访问记录"""
    device_id: str = ""
    session_id: str = ""
    page: str = "index"


@app.post("/visit")
def record_visit(req: VisitRecord):
    """记录页面访问（前端加载时调用）"""
    record_access(device_id=req.device_id, session_id=req.session_id, action="visit", detail=req.page)
    return {"status": "ok"}


@app.get("/admin/stats")
def get_stats(days: int = 30, _token: str = Depends(verify_admin_token)):
    """获取访问统计面板数据（管理员接口）"""
    try:
        stats = get_access_stats(days=min(days, 365))
        return {"status": "success", **stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取统计失败：{str(e)}")


# ==================== 问答反馈 API ====================

class FeedbackRequest(BaseModel):
    """反馈请求"""
    question: str = ""
    answer: str = ""
    source: str = ""
    feedback: str = ""   # "up" 或 "down"
    comment: str = ""
    session_id: str = ""
    device_id: str = ""


@app.post("/feedback")
def submit_feedback(req: FeedbackRequest):
    """提交问答反馈（用户无需登录）"""
    if req.feedback not in ("up", "down"):
        raise HTTPException(status_code=400, detail="feedback 必须是 up 或 down")
    success = save_feedback(
        session_id=req.session_id,
        question=req.question[:500],
        answer=req.answer[:2000],
        source=req.source,
        feedback=req.feedback,
        comment=req.comment[:500],
        device_id=req.device_id
    )
    if success:
        return {"status": "success", "message": "感谢您的反馈！"}
    else:
        raise HTTPException(status_code=500, detail="提交反馈失败")


@app.get("/admin/feedback/stats")
def get_feedback_stats_api(days: int = 30, _token: str = Depends(verify_admin_token)):
    """获取反馈统计（管理员接口）"""
    try:
        stats = get_feedback_stats(days=min(days, 365))
        return {"status": "success", **stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取反馈统计失败：{str(e)}")


if __name__ == "__main__":
    import uvicorn
    _host = os.getenv("HOST", "0.0.0.0")
    _port = int(os.getenv("PORT", "8008"))
    logger.info(f"AI 数字员工启动中... {_host}:{_port}")
    logger.info(f"模型: {MODEL} | 向量模型: {os.getenv('EMBEDDING_MODEL', 'BAAI/bge-m3')}")
    uvicorn.run(app, host=_host, port=_port)
