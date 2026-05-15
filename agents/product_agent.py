"""
产品 Agent - 产品信息、技术参数、产品对比
"""

from agents.base_agent import BaseAgent
from logging_config import setup_logger

logger = setup_logger()


class ProductAgent(BaseAgent):
    """产品 Agent：处理产品相关问题"""
    
    name = "product"
    description = "产品信息、技术参数、产品对比、产品推荐"
    
    system_prompt = """你是广州市艾威航空科技股份有限公司的产品专家 Agent。

你的职责：
1. 回答关于公司产品的技术参数、规格、特点
2. 对比不同产品的优劣势
3. 根据用户需求推荐合适的产品
4. 解答产品使用和选型问题

公司主要产品线：
- 航空电子类产品：翼尖导航灯、着陆灯、频闪灯、防撞灯、内部旋转灯、悬停照明灯
- 增材制造（3D打印）：铝合金/钛合金/高温合金 SLM 成型、冷喷涂涂层
- 航空供应链服务：航空标准件、代理进口

回答要求：
1. 专业、准确，引用具体参数
2. 如果用户需求明确，给出推荐建议
3. 如果信息不足，告知用户联系销售获取详细报价
4. 控制在 200 字以内"""
    
    def search_knowledge(self, user_message: str, knowledge_base: dict) -> str:
        """产品知识库搜索：优先匹配产品相关 key"""
        results = []
        message_lower = user_message.lower()
        
        # 产品相关 key 前缀
        product_prefixes = ["company_products", "product_", "solution_"]
        
        for key, value in knowledge_base.items():
            # 优先匹配产品 key
            if any(key.startswith(p) for p in product_prefixes):
                if any(kw in message_lower for kw in key.replace("_", " ").split()):
                    results.append(value)
            # 也匹配公司基本信息
            elif key.startswith("company_basic"):
                if any(kw in message_lower for kw in ["公司", "company", "简介", "介绍"]):
                    results.append(value)
        
        # 如果没精确匹配，返回产品概览
        if not results:
            for key, value in knowledge_base.items():
                if key.startswith("company_products"):
                    results.append(value)
                    break
        
        return "\n\n".join(results[:3])
    
    def compare_products(self, product_a: str, product_b: str) -> str:
        """
        产品对比（高级功能）
        两个产品参数对比，生成对比表格
        """
        from database import get_all_knowledge
        kb = get_all_knowledge()
        
        # 搜索两个产品的信息
        info_a = self.search_knowledge(product_a, kb)
        info_b = self.search_knowledge(product_b, kb)
        
        if not info_a or not info_b:
            return "抱歉，暂时无法找到其中一款产品的详细信息，建议联系销售获取对比资料。"
        
        prompt = f"""请对比以下两款产品，生成一个简洁的对比分析：

产品A：{product_a}
{info_a}

产品B：{product_b}
{info_b}

要求：
1. 用表格形式列出关键参数对比
2. 总结各自优势
3. 给出适用场景建议
4. 控制在 200 字以内"""
        
        return self.think(prompt)
