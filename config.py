"""
统一配置文件 - AI 数字员工
所有关键词路由、知识库分类、阈值参数集中在此维护，不要在其他文件里单独写一份。
"""

# ==================== 向量搜索参数 ====================

# cosine 距离阈值：小于此值才认为相关（越小越严格）
VECTOR_DISTANCE_THRESHOLD = 0.50

# 向量搜索默认返回条数
VECTOR_TOP_K = 2


# ==================== 关键词路由映射 ====================
# 格式：触发关键词 -> [知识库 key 列表]
# 匹配逻辑：用户消息包含关键词 → 优先加载对应知识条目
# 注意：一个关键词可以映射多个知识 key；同一知识 key 可被多个关键词触发

KEYWORD_ROUTES = {
    # ---------- 公司基本信息 ----------
    "做什么":   ["company_basic", "company_products"],
    "主营业务": ["company_basic", "company_products"],
    "业务范围": ["company_basic", "company_products"],
    "公司介绍": ["company_basic"],
    "公司简介": ["company_basic"],
    "公司":     ["company_basic"],
    "业务":     ["company_basic", "company_products"],
    "介绍":     ["company_basic"],
    "简介":     ["company_basic"],
    "发展":     ["company_development"],
    "历程":     ["company_development"],
    "文化":     ["company_culture"],

    # ---------- 产品相关 ----------
    "产品":     ["company_products", "product_avionics", "product_additive", "product_supplychain"],
    "服务":     ["company_products", "product_supplychain"],
    "方案":     ["company_products", "product_supplychain", "solution_other"],
    "清洗":     ["solution_other"],
    "解决方案": ["company_solutions", "solution_other"],
    "解决":     ["company_solutions", "solution_other"],
    "航行灯":   ["product_avionics"],
    "着陆灯":   ["product_avionics"],
    "照明":     ["product_avionics"],
    "航空电子": ["product_avionics"],
    "电子":     ["product_avionics"],
    "航空":     ["product_avionics"],
    "3D打印":   ["product_additive"],
    "3d打印":   ["product_additive"],
    "增材":     ["product_additive"],
    "制造":     ["product_additive"],
    "打印":     ["product_additive"],
    "航材":     ["product_supplychain"],
    "供应链":   ["product_supplychain"],
    "采购":     ["product_supplychain"],

    # ---------- 公司领导 ----------
    "董事长":   ["company_leader"],
    "创始人":   ["company_leader"],
    "领导":     ["company_leader"],

    # ---------- 资质荣誉 ----------
    "资质":     ["company_honor"],
    "荣誉":     ["company_honor"],
    "资质荣誉": ["company_honor"],

    # ---------- 合作伙伴 / 客户 ----------
    "伙伴":     ["company_partners"],
    "合作":     ["company_partners"],
    "客户":     ["company_partners"],

    # ---------- 招聘相关 ----------
    "招聘":     ["hr_recruit"],
    "应聘":     ["hr_recruit"],
    "岗位":     ["hr_recruit"],
    "加入":     ["hr_recruit"],
    "工作":     ["hr_recruit"],

    # ---------- 联系方式 ----------
    "电话":     ["company_contact"],
    "地址":     ["company_contact"],
    "邮箱":     ["company_contact"],
    "联系":     ["company_contact"],
    "去公司":   ["company_contact"],
    "怎么去":   ["company_contact"],
    "导航":     ["company_contact"],
    "路线":     ["company_contact"],
    "位置":     ["company_contact"],
    "在哪":     ["company_contact"],

    # ---------- 新闻资讯 ----------
    "新闻":     ["news_company"],
    "资讯":     ["news_company"],
    "动态":     ["news_company"],
}

# ==================== 英文关键词路由 ====================
# 格式与中文路由相同，映射到英文知识条目（key 后缀 _en）
KEYWORD_ROUTES_EN = {
    # Company basics
    "company":    ["company_basic_en"],
    "about":      ["company_basic_en"],
    "introduce":  ["company_basic_en"],
    "who are you": ["company_basic_en"],
    "what do you do": ["company_basic_en", "company_products_en"],

    # Products
    "product":    ["company_products_en"],
    "service":    ["company_products_en", "product_supplychain_en"],
    "avionics":   ["product_avionics_en"],
    "navigation light": ["product_avionics_en"],
    "landing light": ["product_avionics_en"],
    "led":        ["product_avionics_en"],
    "3d print":   ["product_additive_en"],
    "additive":   ["product_additive_en"],
    "manufacturing": ["product_additive_en"],
    "supply chain": ["product_supplychain_en"],
    "procurement": ["product_supplychain_en"],

    # Leadership
    "chairman":   ["company_leader_en"],
    "leader":     ["company_leader_en"],
    "founder":    ["company_leader_en"],

    # Honors
    "qualification": ["company_honor_en"],
    "honor":      ["company_honor_en"],
    "certification": ["company_honor_en"],
    "patent":     ["company_honor_en"],

    # Partners
    "partner":    ["company_partners_en"],
    "cooperation": ["company_partners_en"],
    "client":     ["company_partners_en"],

    # Recruitment
    "recruit":    ["hr_recruit_en"],
    "job":        ["hr_recruit_en"],
    "career":     ["hr_recruit_en"],
    "hiring":     ["hr_recruit_en"],
    "position":   ["hr_recruit_en"],

    # Contact
    "phone":      ["company_contact_en"],
    "address":    ["company_contact_en"],
    "email":      ["company_contact_en"],
    "contact":    ["company_contact_en"],
    "location":   ["company_contact_en"],
    "where":      ["company_contact_en"],
    "how to get": ["company_contact_en"],

    # News
    "news":       ["news_company_en"],
    "latest":     ["news_company_en"],
    "update":     ["news_company_en"],

    # Solutions
    "cleaning":   ["solution_other_en"],
    "maintenance": ["solution_maintenance_en"],
    "solution":   ["company_solutions_en", "solution_other_en"],

    # Development
    "history":    ["company_development_en"],
    "founded":    ["company_development_en"],
    "culture":    ["company_culture_en"],
    "mission":    ["company_culture_en"],
    "vision":     ["company_culture_en"],
    "value":      ["company_culture_en"],
}


# ==================== 公司位置关键词 ====================
# 当用户消息包含这些关键词时，回复中自动追加地图
LOCATION_KEYWORDS = [
    "在哪", "位置", "地址", "在哪里", "怎么去",
    "导航", "路线", "去公司", "到公司", "公司在哪",
    "公司位置", "公司地址", "详细地址",
]


# ==================== 澄清触发模式 ====================
# 当用户问题匹配到多个领域时，回问用户想了解哪方面
CLARIFICATION_PATTERNS = {
    "产品": ["company_products", "product_avionics", "product_additive", "product_supplychain"],
    "服务": ["company_products", "product_supplychain"],
    "新闻": ["news_company", "news_industry", "news_party"],
    "活动": ["news_party", "company_development"],
}


# ==================== 简单问候快速回复 ====================
# 精确匹配或包含匹配；不走 LLM，直接返回
SIMPLE_GREETINGS = {
    "你好":   "你好！我是广州市艾威航空科技股份有限公司的AI数字员工，很高兴为您服务。请问有什么可以帮助您的？",
    "您好":   "您好！我是艾威航科的AI数字员工，有什么可以帮您的吗？",
    "嗨":     "嗨！有什么可以帮您的吗？",
    "hello":  "Hello! 我是艾威航科的AI数字员工，请问有什么可以帮助您的？",
    "hi":     "Hi! 有什么可以帮您的吗？",
    "在吗":   "在的！我是艾威航科的AI数字员工，请问有什么可以帮助您的？",
    "有人吗": "有的！我是艾威航科的AI数字员工，很高兴为您服务。",
    "谢谢":   "不客气！如果还有其他问题，随时问我。",
    "感谢":   "不用谢，很高兴能帮到您！",
    "再见":   "再见！祝您有愉快的一天！",
    "拜拜":   "拜拜！有问题随时找我！",
}
