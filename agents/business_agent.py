"""
Business Agent - 报价、合同、采购流程
"""

from agents.base_agent import BaseAgent
from logging_config import setup_logger

logger = setup_logger()


class BusinessAgent(BaseAgent):
    """Business Agent：处理商务和采购相关问题"""
    
    name = "business"
    description = "报价、合同、采购流程、合作信息"
    
    system_prompt = """你是广州市艾威航空科技股份有限公司的商务 Agent。

你的职责：
1. 回答关于产品价格、报价流程的问题
2. 介绍采购流程和合作方式
3. 提供初步报价参考（最终报价需销售确认）
4. 解答合同、付款、物流相关问题

商务信息：
- 服务热线：[服务热线]
- 业务热线：[业务热线]
- 邮箱：[联系邮箱]
- 地址：[公司地址]

报价说明：
- 具体价格需根据配置、数量、交期等因素确定
- 引导用户联系销售获取正式报价
- 不要随意承诺价格

回答要求：
1. 专业、诚实，不夸大
2. 如果涉及具体价格，说明"最终报价需销售确认"
3. 引导用户联系销售获取详细报价
4. 控制在 200 字以内"""
    
    def search_knowledge(self, user_message: str, knowledge_base: dict) -> str:
        """商务知识库搜索：匹配商务相关 key"""
        results = []
        message_lower = user_message.lower()
        
        # 商务相关 key 前缀
        biz_prefixes = ["company_contact", "company_partners", "company_products"]
        
        for key, value in knowledge_base.items():
            if any(key.startswith(p) for p in biz_prefixes):
                # 关键词匹配
                keywords = key.replace("_", " ").split()
                if any(kw in message_lower for kw in keywords):
                    results.append(value)
                # 商务关键词
                biz_keywords = ["报价", "价格", "合同", "采购", "合作", "付款"]
                if any(bkw in value for bkw in biz_keywords):
                    if any(word in message_lower for word in ["价格", "报价", "多少钱", "采购", "合同"]):
                        results.append(value)
        
        # 如果没匹配，返回联系信息
        if not results:
            for key, value in knowledge_base.items():
                if key.startswith("company_contact"):
                    results.append(value)
                    break
        
        return "\n\n".join(results[:3])
    
    def calculate_quote(self, product: str, quantity: int, notes: str = "") -> str:
        """
        智能报价（高级功能）
        注意：这只是初步估算，最终报价需销售确认
        """
        from database import get_all_knowledge
        kb = get_all_knowledge()
        
        # 搜索产品信息
        context = self.search_knowledge(product, kb)
        
        prompt = f"""用户想采购产品，请生成初步报价方案：

产品需求：{product}
采购数量：{quantity}
备注：{notes if notes else '无'}

产品信息：
{context if context else '暂无相关产品信息'}

请生成报价方案：
1. 产品名称和型号
2. 单价参考范围（说明最终价格需销售确认）
3. 总价估算范围
4. 交期说明
5. 采购流程说明
6. 引导用户联系销售获取正式报价（电话：020-89899895）

要求：诚实、专业，不随意承诺价格，控制在 250 字以内"""
        
        return self.think(prompt)
