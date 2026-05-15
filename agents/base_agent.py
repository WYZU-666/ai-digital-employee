"""
Base Agent - 专业 Agent 基类
所有专业 Agent 继承此类
"""

import os
import requests
from typing import Optional
from logging_config import setup_logger

logger = setup_logger()

# 从 .env 读取配置
from dotenv import load_dotenv
load_dotenv()

API_KEY = os.getenv("SILICONFLOW_API_KEY", "")
BASE_URL = os.getenv("SILICONFLOW_BASE_URL", "https://api.siliconflow.cn/v1")
MODEL = os.getenv("MODEL_NAME", "deepseek-ai/DeepSeek-V3")


class BaseAgent:
    """专业 Agent 基类"""
    
    # 子类需覆盖
    name: str = "base"
    description: str = "基础 Agent"
    system_prompt: str = "你是一个专业的AI助手。"
    
    def __init__(self):
        self.api_key = API_KEY
        self.base_url = BASE_URL
        self.model = MODEL
    
    def think(self, user_message: str, context: str = "", history: list = None) -> str:
        """
        Agent 思考：调用 LLM 生成回复
        子类可以覆盖此方法实现自定义逻辑
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        system_prompt = self.system_prompt
        if context:
            system_prompt += f"\n\n[参考信息]\n{context}"
        
        messages = [{"role": "system", "content": system_prompt}]
        if history:
            messages.extend(history[-6:])  # 只取最近 6 条
        messages.append({"role": "user", "content": user_message})
        
        data = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 800,
        }
        
        try:
            resp = requests.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=data,
                timeout=(10, 60)
            )
            resp.raise_for_status()
            result = resp.json()
            return result["choices"][0]["message"]["content"].strip()
        except Exception as e:
            logger.error(f"[{self.name}] LLM 调用失败: {e}")
            return ""
    
    def search_knowledge(self, user_message: str, knowledge_base: dict) -> str:
        """
        从知识库中搜索相关内容
        子类可以覆盖此方法实现自定义搜索逻辑
        """
        results = []
        message_lower = user_message.lower()
        
        for key, value in knowledge_base.items():
            # 简单关键词匹配
            key_lower = key.lower()
            if any(kw in message_lower for kw in key_lower.split("_")):
                results.append(value)
            # 内容匹配
            elif any(word in value.lower() for word in message_lower.split() if len(word) > 1):
                results.append(value)
        
        return "\n\n".join(results[:5])  # 最多返回 5 条
    
    def execute(self, user_message: str, context: str = "", history: list = None) -> dict:
        """
        执行 Agent 任务
        返回: {"agent": self.name, "reply": "...", "confidence": 0.0-1.0}
        """
        # 1. 搜索知识库
        from database import get_all_knowledge
        kb = get_all_knowledge()
        knowledge = self.search_knowledge(user_message, kb)
        
        # 2. 调用 LLM 生成回复
        reply = self.think(user_message, knowledge, history)
        
        # 3. 计算置信度（基于知识库匹配程度）
        confidence = 0.8 if knowledge else 0.5
        
        return {
            "agent": self.name,
            "reply": reply,
            "confidence": confidence,
            "has_knowledge": bool(knowledge),
        }
