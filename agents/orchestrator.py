"""
Agent 编排器 - 多 Agent 协作的调度中心
职责：根据 Router Agent 的判断，编排多个 Agent 协作完成任务
"""

from typing import Dict, List, Optional
from logging_config import setup_logger

from agents.router import classify_intent, should_use_multi_agent, decompose_task
from agents.product_agent import ProductAgent
from agents.hr_agent import HRAgent
from agents.tech_agent import TechAgent
from agents.business_agent import BusinessAgent
from agents.summarizer import SummaryAgent

logger = setup_logger()

# Agent 注册表
AGENT_REGISTRY = {
    "product": ProductAgent,
    "hr": HRAgent,
    "tech": TechAgent,
    "business": BusinessAgent,
}


class AgentOrchestrator:
    """Agent 编排器 - 多 Agent 协作调度"""
    
    def __init__(self):
        # 延迟初始化 Agent 实例（避免启动时全部加载）
        self._agents: Dict[str, object] = {}
        self.summary_agent = SummaryAgent()
    
    def _get_agent(self, name: str) -> object:
        """获取 Agent 实例（懒加载）"""
        if name not in self._agents:
            agent_class = AGENT_REGISTRY.get(name)
            if agent_class:
                self._agents[name] = agent_class()
        return self._agents.get(name)
    
    def _single_agent_dispatch(self, user_message: str, intent: str, history: list = None) -> dict:
        """
        单 Agent 分发：调用指定 Agent 处理
        """
        agent = self._get_agent(intent)
        if not agent:
            # 没有对应 Agent，返回 None
            return None
        
        logger.info(f"[Orchestrator] 单 Agent 分发: {intent}")
        
        result = agent.execute(user_message, history=history)
        return result
    
    def _multi_agent_dispatch(self, user_message: str, intents: List[str], history: list = None) -> dict:
        """
        多 Agent 分发：并行调用多个 Agent，然后汇总
        """
        logger.info(f"[Orchestrator] 多 Agent 分发: {intents}")
        
        # 1. 并行调用各 Agent
        agent_results = []
        for intent in intents:
            agent = self._get_agent(intent)
            if agent:
                result = agent.execute(user_message, history=history)
                agent_results.append(result)
        
        if not agent_results:
            return None
        
        # 2. Summary Agent 汇总
        logger.info(f"[Orchestrator] 汇总 {len(agent_results)} 个 Agent 结果")
        final_reply = self.summary_agent.summarize(user_message, agent_results)
        
        return {
            "agent": "multi",
            "reply": final_reply,
            "agents_used": [r["agent"] for r in agent_results],
            "confidence": sum(r["confidence"] for r in agent_results) / len(agent_results),
        }
    
    def run(self, user_message: str, history: list = None) -> Optional[dict]:
        """
        主入口：运行 Agent 编排
        
        流程：
        1. Router Agent 识别意图
        2. 判断是否需要多 Agent
        3. 分发任务
        4. 汇总结果
        
        返回:
            {"agent": "xxx", "reply": "...", "confidence": 0.x}
            或 None（表示不走 Agent 流程）
        """
        # 1. 意图分类
        main_intent, all_intents, confidence = classify_intent(user_message)
        
        # 2. 如果是 general 意图，不走 Agent 流程
        if main_intent == "general":
            logger.info(f"[Orchestrator] 通用意图，跳过 Agent 流程")
            return None
        
        # 3. 判断是否多 Agent
        if should_use_multi_agent(user_message):
            # 多 Agent 协作
            task = decompose_task(user_message)
            result = self._multi_agent_dispatch(
                user_message,
                task["intents"],
                history
            )
        else:
            # 单 Agent 处理
            result = self._single_agent_dispatch(
                user_message,
                main_intent,
                history
            )
        
        if result:
            logger.info(
                f"[Orchestrator] 完成 | agent={result.get('agent')} | "
                f"confidence={result.get('confidence', 0):.2f} | "
                f"reply_len={len(result.get('reply', ''))}"
            )
        
        return result


# 全局编排器实例
orchestrator = AgentOrchestrator()
