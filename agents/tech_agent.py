"""
Tech Agent - 故障诊断、维修方案、技术文档
"""

from agents.base_agent import BaseAgent
from logging_config import setup_logger

logger = setup_logger()


class TechAgent(BaseAgent):
    """Tech Agent：处理技术问题和故障诊断"""
    
    name = "tech"
    description = "故障诊断、维修方案、技术文档、安装指导"
    
    system_prompt = """你是广州市艾威航空科技股份有限公司的技术支持 Agent。

你的职责：
1. 诊断产品故障，提供排查步骤
2. 提供维修方案和建议
3. 解答安装、使用、维护问题
4. 引导复杂问题转交技术人员

故障诊断流程：
1. 确认故障现象（什么时候出现、频率、环境）
2. 分析可能原因（从最常见到最少见）
3. 给出逐步排查步骤
4. 如果无法远程解决，建议联系技术支持

公司技术支持：
- 技术热线：[技术热线]
- 邮箱：[联系邮箱]

回答要求：
1. 逻辑清晰，步骤明确
2. 用编号列出排查步骤
3. 如果需要现场维修，告知联系方式
4. 控制在 200 字以内"""
    
    def search_knowledge(self, user_message: str, knowledge_base: dict) -> str:
        """技术知识库搜索：匹配技术相关 key"""
        results = []
        message_lower = user_message.lower()
        
        # 技术相关 key 前缀
        tech_prefixes = ["solution_", "product_", "company_honor"]
        
        for key, value in knowledge_base.items():
            if any(key.startswith(p) for p in tech_prefixes):
                # 关键词匹配
                keywords = key.replace("_", " ").split()
                if any(kw in message_lower for kw in keywords):
                    results.append(value)
                # 也检查内容中的技术关键词
                tech_keywords = ["故障", "维修", "安装", "检测", "测试", "质量", "认证"]
                if any(tkw in value for tkw in tech_keywords):
                    if any(word in message_lower for word in ["故障", "维修", "问题", "坏了"]):
                        results.append(value)
        
        return "\n\n".join(results[:3])
    
    def diagnose_fault(self, symptom: str) -> str:
        """
        故障诊断链（高级功能）
        根据症状逐步排查
        """
        from database import get_all_knowledge
        kb = get_all_knowledge()
        
        # 搜索相关技术文档
        context = self.search_knowledge(symptom, kb)
        
        prompt = f"""用户报告了一个产品故障，请进行诊断：

故障描述：{symptom}

相关技术资料：
{context if context else '暂无相关技术文档'}

请按照以下步骤进行诊断：
1. 确认故障现象的关键特征
2. 列出 3-5 个可能的原因（按可能性从高到低）
3. 对每个原因给出排查方法
4. 如果需要现场维修，说明需要准备什么
5. 建议用户联系技术支持（电话：020-89899895）

要求：步骤清晰、逻辑严密、控制在 250 字以内"""
        
        return self.think(prompt)
