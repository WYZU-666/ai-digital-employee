"""
Router Agent - 意图识别 + 任务分发
职责：分析用户意图，决定调用哪些专业 Agent
"""

import re
from typing import List, Tuple
from logging_config import setup_logger

logger = setup_logger()

# 意图分类定义
INTENT_CATEGORIES = {
    "product": {
        "keywords": [
            "产品", "航行灯", "着陆灯", "导航灯", "频闪灯", "防撞灯",
            "内部旋转灯", "悬停照明灯", "3D打印", "增材", "制造",
            "供应链", "航材", "标准件", "采购", "价格", "报价",
            "参数", "规格", "型号", "AWMB", "DroneV", "HeliHover",
            "EyeBeam", "PosiStrobe", "Ultra Embedded",
            # 英文
            "product", "avionics", "light", "lamp", "LED",
            "3d print", "additive", "supply chain",
        ],
        "description": "产品信息、技术参数、价格报价、产品对比",
    },
    "hr": {
        "keywords": [
            "招聘", "应聘", "岗位", "工作", "加入", "面试",
            "薪资", "待遇", "福利", "简历", "投递",
            "公司文化", "企业文化", "使命", "愿景", "价值观",
            "发展历程", "成立", "历史",
            # 英文
            "recruit", "job", "career", "hiring", "position",
            "culture", "mission", "vision",
        ],
        "description": "招聘信息、公司文化、发展历程",
    },
    "tech": {
        "keywords": [
            "故障", "维修", "排查", "问题", "坏了", "不亮",
            "闪烁", "异常", "损坏", "修理", "维护",
            "技术", "安装", "使用", "操作", "手册", "说明书",
            "检测", "测试", "质量", "认证", "适航",
            # 英文
            "fault", "repair", "maintenance", "troubleshoot",
            "install", "manual", "test", "certification",
        ],
        "description": "故障诊断、维修方案、技术文档、安装指导",
    },
    "business": {
        "keywords": [
            "报价", "价格", "多少钱", "费用", "成本",
            "合同", "协议", "合作", "采购流程", "下单",
            "付款", "结算", "发票", "物流", "发货",
            "合作伙伴", "客户", "案例",
            # 英文
            "price", "quote", "cost", "contract", "order",
            "payment", "invoice", "partner", "client",
        ],
        "description": "报价、合同、采购流程、合作信息",
    },
    "contact": {
        "keywords": [
            "联系", "电话", "邮箱", "地址", "在哪", "怎么去",
            "导航", "路线", "位置", "到公司",
        ],
        "description": "联系方式、公司地址",
    },
}

# 复合意图模式（一句话涉及多个领域）
COMPOUND_PATTERNS = [
    # 产品 + 报价
    (r"(产品|航行灯|着陆灯).{0,20}(价格|报价|多少钱)", ["product", "business"]),
    (r"(价格|报价|多少钱).{0,20}(产品|航行灯|着陆灯)", ["business", "product"]),
    # 产品 + 售后
    (r"(产品|航行灯|着陆灯).{0,20}(维修|售后|故障)", ["product", "tech"]),
    (r"(维修|售后|故障).{0,20}(产品|航行灯|着陆灯)", ["tech", "product"]),
    # 招聘 + 联系
    (r"(招聘|应聘|岗位).{0,20}(联系|电话|邮箱)", ["hr", "contact"]),
    # 产品 + 技术参数
    (r"(技术参数|规格|型号).{0,20}(产品|航行灯)", ["product", "tech"]),
]


def classify_intent(user_message: str) -> Tuple[str, List[str], float]:
    """
    意图分类：判断用户消息属于哪个/哪些领域
    
    返回: (主意图, [所有匹配的意图列表], 置信度)
    """
    message = user_message.lower().strip()
    
    # 1. 先检查复合意图模式
    for pattern, intents in COMPOUND_PATTERNS:
        if re.search(pattern, message):
            confidence = 0.9
            logger.info(f"复合意图匹配: {intents} | 消息={message[:50]}")
            return intents[0], intents, confidence
    
    # 2. 单意图分类：统计每个类别的关键词命中数
    scores = {}
    for category, config in INTENT_CATEGORIES.items():
        hit_count = 0
        for keyword in config["keywords"]:
            if keyword in message:
                hit_count += 1
        if hit_count > 0:
            scores[category] = hit_count
    
    if not scores:
        # 没有命中任何类别，返回 general
        return "general", ["general"], 0.5
    
    # 取得分最高的作为主意图
    sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    main_intent = sorted_scores[0][0]
    
    # 所有意图（得分 > 0 的都算）
    all_intents = [intent for intent, _ in sorted_scores if _ > 0]
    
    # 置信度：基于命中数计算
    max_score = sorted_scores[0][1]
    confidence = min(0.5 + max_score * 0.15, 0.95)
    
    logger.info(f"意图分类: 主={main_intent}, 所有={all_intents}, 置信度={confidence:.2f} | 消息={message[:50]}")
    
    return main_intent, all_intents, confidence


def should_use_multi_agent(user_message: str) -> bool:
    """
    判断是否需要多 Agent 协作
    条件：涉及 2 个及以上领域
    """
    _, all_intents, _ = classify_intent(user_message)
    # 去掉 general
    real_intents = [i for i in all_intents if i != "general"]
    return len(real_intents) >= 2


def decompose_task(user_message: str) -> dict:
    """
    将复合意图拆解为子任务
    
    返回: {
        "intents": ["product", "business"],
        "sub_tasks": {
            "product": "用户关于产品的问题",
            "business": "用户关于报价的问题",
        }
    }
    """
    _, all_intents, _ = classify_intent(user_message)
    real_intents = [i for i in all_intents if i != "general"]
    
    # 简单拆解：将原消息复制给每个 Agent（让各 Agent 自己提取相关信息）
    sub_tasks = {}
    for intent in real_intents:
        sub_tasks[intent] = user_message
    
    return {
        "intents": real_intents,
        "sub_tasks": sub_tasks,
    }
