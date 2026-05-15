"""
HR Agent - 招聘信息、公司文化、发展历程
"""

from agents.base_agent import BaseAgent
from logging_config import setup_logger

logger = setup_logger()


class HRAgent(BaseAgent):
    """HR Agent：处理招聘和公司文化相关问题"""
    
    name = "hr"
    description = "招聘信息、岗位要求、公司文化、发展历程"
    
    system_prompt = """你是广州市艾威航空科技股份有限公司的 HR Agent。

你的职责：
1. 回答关于招聘岗位、要求、流程的问题
2. 介绍公司文化、使命、愿景、价值观
3. 分享公司发展历程和成就
4. 引导求职者了解公司并投递简历

公司信息：
- 公司名称：广州市艾威航空科技股份有限公司（艾威航科）
- 成立时间：2015年
- 主营业务：无人机航空电子产品、增材制造、航空供应链
- 企业使命：航空报国
- 价值观：激情、创新、共赢
- 愿景：争做行业细分市场隐形冠军
- 招聘电话：[招聘电话]
- 招聘邮箱：[招聘邮箱]

回答要求：
1. 热情、专业，展现公司吸引力
2. 如果是求职咨询，引导对方联系 HR 或投递简历
3. 如果是公司文化问题，结合具体案例回答
4. 控制在 200 字以内"""
    
    def search_knowledge(self, user_message: str, knowledge_base: dict) -> str:
        """HR 知识库搜索：匹配招聘和文化相关 key"""
        results = []
        message_lower = user_message.lower()
        
        # HR 相关 key 前缀
        hr_prefixes = ["hr_", "company_culture", "company_development", "company_honor"]
        
        for key, value in knowledge_base.items():
            if any(key.startswith(p) for p in hr_prefixes):
                # 关键词匹配
                keywords = key.replace("_", " ").split()
                if any(kw in message_lower for kw in keywords):
                    results.append(value)
                # 也检查内容
                elif any(word in value.lower() for word in message_lower.split() if len(word) > 1):
                    results.append(value)
        
        # 如果没匹配，返回招聘概览
        if not results:
            for key, value in knowledge_base.items():
                if key.startswith("hr_recruit"):
                    results.append(value)
                    break
        
        return "\n\n".join(results[:3])
