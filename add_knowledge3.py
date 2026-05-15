import requests

# 从官网产品服务页面提取的知识
knowledge_data = [
    {
        "key": "product_avionics",
        "value": "航空电子类产品：公司设有航电研制中心，专注飞机照明系统的国产化替代和客制化解决方案。主要产品包括翼尖导航/频闪/位置灯、内部旋转灯、悬停照明灯等。在国内无人机、通航飞机照明市场占有率超过60%，参与国家重型直升机项目照明系统研制。拥有7年以上经验，是多家国际航空照明品牌亚太区经销商，获得相关产品专利8项。"
    },
    {
        "key": "product_additive",
        "value": "增材制造及研发：拥有企业增材制造工程技术中心，两大核心技术：激光选区熔化工艺(SLM)用于铝合金、钛合金、高温合金成型；冷喷涂工艺用于复合涂层制备，具有耐电弧、导电、耐磨、耐腐蚀优势。服务领域包括航空（非结构件研发）、轨道交通（接触网系统强化修复）、航天（拓扑优化减重）、电子电器（导电涂层）、无人机（原型论证与量产）。"
    },
    {
        "key": "product_supplychain",
        "value": "航空产品供应链服务：专注航空标准件供应链保障，提供代理进口和自主研发两种服务方式。拥有海外资源优势，与国内外优质供应商长期战略合作。通过'AIWAY数字化'信息管理平台分析用户需求，提供客制化供应链服务。航空标准件占整机零件数量70%-80%。"
    },
    {
        "key": "contact_detail",
        "value": "详细联系方式：服务热线[服务热线]，业务热线[业务热线]，服务电话[服务电话]，邮箱[联系邮箱]，微信公众号'[公司简称]'。地址：[公司详细地址]。"
    }
]

# 批量添加到知识库
url = "http://localhost:8002/knowledge/add"

print("开始添加产品服务知识库内容...\n")
for item in knowledge_data:
    try:
        params = {"key": item['key'], "value": item['value']}
        response = requests.post(url, params=params)
        if response.status_code == 200:
            print(f"[OK] 添加成功: {item['key']}")
        else:
            print(f"[FAIL] 添加失败: {item['key']} - {response.text}")
    except Exception as e:
        print(f"[ERROR] 错误: {item['key']} - {e}")

print("\n知识库添加完成！")
