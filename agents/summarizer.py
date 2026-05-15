"""
Summary Agent - 汇总多个 Agent 的结果，生成最终回复
"""

import os
import requests
from typing import List, Dict
from logging_config import setup_logger

logger = setup_logger()

from dotenv import load_dotenv
load_dotenv()

API_KEY = os.getenv("SILICONFLOW_API_KEY", "")
BASE_URL = os.getenv("SILICONFLOW_BASE_URL", "https://api.siliconflow.cn/v1")
MODEL = os.getenv("MODEL_NAME", "deepseek-ai/DeepSeek-V3")


class SummaryAgent:
    """Summary Agent：汇总多个 Agent 的结果"""
    
    name = "summary"
    description = "综合多个 Agent 的回复，生成连贯的最终回复"
    
    system_prompt = """你是 AI 数字员工的汇总中心。

你的职责：
1. 综合多个专业 Agent 的回复，生成一个连贯、完整的回答
2. 去除重复信息
3. 按逻辑顺序组织内容
4. 保持回答简洁、专业

合并规则：
1. 保留各 Agent 回复的核心信息
2. 如果多个 Agent 说了相同内容，只保留一次
3. 按重要性排序（用户最关心的放前面）
4. 用自然语言串联，不要出现"Agent A 说..."这样的表述
5. 总字数控制在 300 字以内"""
    
    def summarize(self, user_message: str, agent_results: List[Dict]) -> str:
        """
        汇总多个 Agent 的结果
        
        参数:
            user_message: 用户原始消息
            agent_results: 各 Agent 的回复列表
                [{"agent": "product", "reply": "...", "confidence": 0.8}, ...]
        
        返回:
            综合后的回复
        """
        if not agent_results:
            return "抱歉，暂时无法回答您的问题，请稍后再试。"
        
        # 如果只有一个 Agent 结果，直接返回
        if len(agent_results) == 1:
            return agent_results[0]["reply"]
        
        # 构建汇总 prompt
        agent_replies = []
        for i, result in enumerate(agent_results, 1):
            agent_name = result.get("agent", "unknown")
            reply = result.get("reply", "")
            confidence = result.get("confidence", 0.5)
            agent_replies.append(
                f"【{agent_name} Agent 回复】（置信度: {confidence:.0%}）\n{reply}"
            )
        
        all_replies = "\n\n".join(agent_replies)
        
        prompt = f"""用户问题：{user_message}

以下是多个专业 Agent 的回复：

{all_replies}

请综合以上回复，生成一个完整、连贯的回答。

要求：
1. 去除重复内容
2. 按逻辑顺序组织
3. 保留各 Agent 的核心信息
4. 用自然语言串联，不要出现"Agent A 说..."
5. 控制在 300 字以内
6. 如果信息有冲突，优先采信置信度高的回复"""
        
        headers = {
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json"
        }
        
        data = {
            "model": MODEL,
            "messages": [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.5,
            "max_tokens": 600,
        }
        
        try:
            resp = requests.post(
                f"{BASE_URL}/chat/completions",
                headers=headers,
                json=data,
                timeout=(10, 60)
            )
            resp.raise_for_status()
            result = resp.json()
            reply = result["choices"][0]["message"]["content"].strip()
            
            logger.info(f"[Summary] 汇总完成 | Agent数={len(agent_results)} | 回复长度={len(reply)}")
            
            return reply
        except Exception as e:
            logger.error(f"[Summary] LLM 调用失败: {e}")
            # 降级：直接拼接各 Agent 回复
            fallback = []
            for result in agent_results:
                fallback.append(result.get("reply", ""))
            return "\n\n".join(fallback)
