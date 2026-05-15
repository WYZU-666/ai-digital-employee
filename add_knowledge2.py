import requests

# 从官网提取的更多知识库内容
knowledge_data = [
    {
        "key": "company_culture",
        "value": "企业文化：使命是'航空报国'，价值观是'激情、创新、共赢'，愿景是'争做行业细分市场隐形冠军'。发展战略是'一核心三协同'：核心业务是航空金属材料增材制造应用技术研究和航空零部件智能制造一体化的制造服务；协同一为'AIWAY数字化'信息管理平台；协同二为航空供应链保障服务；协同三为高新技术的产业化应用。"
    },
    {
        "key": "company_honor",
        "value": "企业资质与荣誉：国家高新技术企业、海关AEO高级认证企业、ISO9001/AS9120B国际航空质量管理体系认证、中国民航航材分销商资质、CAAC适航认证、广东省'专精特新'企业、广州市首批'专精特新'扶优计划培育企业、广东省航空金属材料增材制造工程技术研究中心（2023年）。知识产权共37项：发明专利3项、实用新型专利23项、商标2项、软件著作权9项。高新技术产品9项。"
    },
    {
        "key": "company_development",
        "value": "发展历程：2015年以中航国际广州公司航空业务为基础，通过混合所有制改革成立。经营方针是'两重一精'：重技术研究投入（成立广东省航空金属材料增材制造工程技术研究中心）、重制造服务化提升（借鉴波音模式）、精益生产制造（条码系统全覆盖、产品全生命周期管理）。"
    }
]

# 批量添加到知识库
url = "http://localhost:8002/knowledge/add"

print("开始添加更多知识库内容...\n")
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
