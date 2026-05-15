import requests

# 公司知识库数据
knowledge_data = [
    {
        "key": "company_basic",
        "value": "广州市艾威航空科技股份有限公司（简称：艾威航科），成立于2015年，是以中航国际广州公司航空业务为基础，通过混合所有制改革成立的高新科技企业。核心定位是以无人机航空电子产品研究与制造为核心，无人机部件研究与制造为协同。"
    },
    {
        "key": "company_products", 
        "value": "公司主要提供三大板块产品与服务：1. 航空电子类产品研制（包括组合式航行灯AWMB3K、着陆灯等）；2. 增材制造及研发；3. 航空产品供应链服务。"
    },
    {
        "key": "company_solutions",
        "value": "艾威清洗方案（航空清洗方案）、移动维修保障等解决方案。"
    },
    {
        "key": "company_partners",
        "value": "合作伙伴包括：北京通航、中国航天、重庆通用航空、中电科、湖南山河科技、中航工业、中国民航局第二研究所、六维航化、whelen、奥凯航空、华夏航空、南方航空、重庆航空、厦门航空等。"
    },
    {
        "key": "company_contact",
        "value": "地址：[公司地址]；服务热线：[服务热线]；服务电话：[服务电话]；邮箱：[联系邮箱]"
    }
]

# 批量添加到知识库
url = "http://localhost:8002/knowledge/add"

print("开始添加知识库内容...\n")
for item in knowledge_data:
    try:
        # 使用 query 参数
        params = {"key": item['key'], "value": item['value']}
        response = requests.post(url, params=params)
        if response.status_code == 200:
            print(f"[OK] 添加成功: {item['key']}")
        else:
            print(f"[FAIL] 添加失败: {item['key']} - {response.text}")
    except Exception as e:
        print(f"[ERROR] 错误: {item['key']} - {e}")

print("\n知识库添加完成！")
