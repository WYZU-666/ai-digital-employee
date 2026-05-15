"""
初始化数据库并导入所有知识库内容
"""
from database import init_db, add_knowledge

# 初始化数据库
init_db()

# 所有知识库内容
knowledge_data = [
    # 公司基础信息
    ("company_basic", """广州市艾威航空科技股份有限公司（简称：艾威航科），成立于2015年，是以中航国际广州公司航空业务为基础，通过混合所有制改革成立的高新科技企业。核心定位是以无人机航空电子产品研究与制造为核心，无人机部件研究与制造为协同。公司致力于航空技术研发与应用，主要业务包括航空设备研发、航空技术服务、航空数据分析等。"""),

    ("company_leader", """公司领导层致力于以技术创新为核心驱动力，推动航空电子产品国产化替代和增材制造技术应用研究。

![公司领导](/static/images/chairman.jpg)"""),

    ("company_products", """公司主要提供三大板块产品与服务：
1. 航空电子类产品研制（包括组合式航行灯AWMB3K、着陆灯等）
2. 增材制造及研发
3. 航空产品供应链服务"""),
    
    ("company_solutions", """艾威清洗方案（航空清洗方案）、移动维修保障等解决方案。"""),
    
    ("company_partners", """合作伙伴包括：北京通航、中国航天、重庆通用航空、中电科、湖南山河科技、中航工业、中国民航局第二研究所、六维航化、whelen、奥凯航空、华夏航空、南方航空、重庆航空、厦门航空等。"""),
    
    ("company_contact", """地址：[公司地址]
服务热线：[服务热线]
服务电话：[服务电话]
邮箱：[联系邮箱]"""),
    
    # 企业文化
    ("company_culture", """企业文化：
- 使命：致力于航空科技领域，推动航空产业发展
- 愿景：成为航空科技领域的领先企业
- 价值观：创新、专业、诚信、共赢
- 发展战略：以技术创新为驱动，以客户需求为导向，持续提升核心竞争力"""),
    
    # 资质荣誉
    ("company_honor", """资质与荣誉：
- 高新技术企业认证
- ISO质量管理体系认证
- 多项航空电子产品专利
- 2026年全资控股子公司广州市沅翊航空科技有限公司荣获大赛三等奖
- 2026年组合式航行灯AWMB3K、着陆灯荣获高品认证
- 2025年公司成立10周年

![资质荣誉](/static/images/资质荣誉.jpg)
![资质荣誉_1](/static/images/资质荣誉_1.jpg)"""),
    
    # 发展历程
    ("company_development", """发展历程：
- 2015年：公司成立，以中航国际广州公司航空业务为基础，通过混合所有制改革成立
- 持续专注于无人机航空电子产品研究与制造
- 2025年：公司成立10周年，组织党建活动
- 2026年：子公司荣获大赛三等奖，产品荣获高品认证

经营方针：以技术创新为核心，以市场需求为导向，持续提升产品质量和服务水平。"""),
    
    # 产品详情
    ("product_avionics", """航空电子类产品：
1. 组合式航行灯 AWMB3K
   - 高性能LED照明系统
   - 适用于各类无人机和通航飞机
   - 符合航空标准要求
   ![航行灯](/static/images/航行灯.jpg)

2. 着陆灯
   - 高亮度照明
   - 长寿命设计
   - 低功耗高性能

3. 其他航空电子产品
   - 航空电子控制系统
   - 传感器及配套设备
   - 90206系列翼尖频闪防撞和导航灯
   ![90206系列翼尖频闪防撞和导航灯](/static/images/90206系列翼尖频闪防撞和导航灯.jpg)
   - Aveo HISL 2200防撞灯
   ![Aveo HISL 2200防撞灯](/static/images/Aveo HISL 2200防撞灯.jpg)
   - 防撞灯
   ![防撞灯](/static/images/防撞灯.jpg)
   - DroneV系列无人机专用翼尖灯
   ![DroneV系列无人机专用翼尖灯](/static/images/DroneV系列 无人机专用翼尖灯.jpg)
   - EyeBeam Mini内部旋转灯
   ![EyeBeam Mini内部旋转灯](/static/images/EyeBeam Mini内部旋转灯.jpg)
   - HeliHover系列悬停照明灯
   ![HeliHover悬停照明灯](/static/images/HeliHover悬停照明灯.jpg)
   ![HeliHover XL悬停照明灯](/static/images/HeliHover XL悬停照明灯.jpg)
   ![HeliHover Mini悬停照明灯](/static/images/HeliHover Mini悬停照明灯.jpg)
   - PosiStrobe Titania频闪灯
   ![PosiStrobe Titania频闪灯](/static/images/PosiStrobe Titania 频闪灯.jpg)
   - Ultra Embedded Galactica翼尖导航频闪灯
   ![Ultra Embedded Galactica翼尖导航频闪灯](/static/images/Ultra Embedded Galactica翼尖导航频闪灯.jpg)"""),
    
    ("product_additive", """增材制造（3D打印）服务：
- 金属材料3D打印
- 航空零部件快速成型
- 复杂结构件制造
- 原型设计与验证
- 小批量定制化生产

技术优势：
- 高精度制造工艺
- 缩短产品开发周期
- 降低制造成本
- 实现复杂结构设计

![增材技术应用场景](/static/images/增材技术应用场景.jpg)
![增减材复合制造系统](/static/images/增减材复合制造系统.jpg)"""),
    
    ("product_supplychain", """航空产品供应链服务：
- 航空零部件采购与供应
- 航材库存管理
- 物流配送服务
- 供应商管理
- 质量控制与检测

服务优势：
- 完善的供应商网络
- 严格的质量管理体系
- 快速响应能力
- 专业的技术支持"""),
    
    # 解决方案
    ("solution_additive_news", """增材制造研究：
公司持续投入增材制造技术研发，在金属材料3D打印、航空零部件制造等领域取得重要进展。通过技术创新，为航空产业提供更高效、更经济的制造解决方案。"""),
    
    ("solution_maintenance", """移动维修保障：
提供航空设备现场维修、技术支持、备件供应等一站式保障服务，确保客户设备正常运行。"""),
    
    ("solution_other", """其他解决方案：
- 艾威清洗方案：专业的航空清洗解决方案
- 技术咨询服务
- 定制化开发服务

![艾威航空飞机环保清洗技术方案](/static/images/艾威航空飞机环保清洗技术方案.jpg)
![艾威飞机地毯结晶干洗技术方案](/static/images/艾威飞机地毯结晶干洗技术方案.jpg)
![艾威航空飞机外表纳米干洗商务方案](/static/images/艾威航空飞机外表纳米干洗商务方案.jpg)
![艾威航空飞机外表纳米干洗培训指导书](/static/images/艾威航空飞机外表纳米干洗培训指导书.jpg)
![艾威航空管理方案](/static/images/艾威航空管理方案.jpg)"""),
    
    # 新闻资讯
    ("news_company", """企业最新资讯：
- 2026年全资控股子公司广州市沅翊航空科技有限公司荣获大赛三等奖
- 2026年组合式航行灯AWMB3K、着陆灯荣获高品认证
- 2025年公司成立10周年，组织党建活动
- 公司持续加大研发投入，推动技术创新"""),
    
    ("news_industry", """行业动态：
关注航空产业发展趋势，积极参与行业交流与合作，推动航空科技进步。"""),
    
    ("news_party", """党建活动：
公司重视党建工作，定期组织党员活动，发挥党员先锋模范作用，促进企业健康发展。

![党建引领谱新篇](/static/images/党建引领谱新篇 砥砺奋进十周年.jpg)
![党建引领谱新篇_1](/static/images/党建引领谱新篇 砥砺奋进十周年_1.jpg)
![党建引领谱新篇_2](/static/images/党建引领谱新篇 砥砺奋进十周年_2.jpg)
![十周年庆典](/static/images/十周年庆典.jpg)"""),
    
    # 人才招聘
    ("hr_recruit", """人才招聘：
公司欢迎有志于航空科技领域的人才加入，共同推进航空事业发展。

招聘岗位：
- 航空电子工程师
- 增材制造工程师
- 供应链管理专员
- 质量管理工程师
- 市场营销人员

联系方式：
邮箱：[招聘邮箱]
电话：[招聘电话]"""),
]

print("开始导入知识库到数据库...\n")

success_count = 0
for key, value in knowledge_data:
    if add_knowledge(key, value):
        print(f"[OK] {key}")
        success_count += 1
    else:
        print(f"[FAIL] {key}")

print(f"\n导入完成！成功导入 {success_count}/{len(knowledge_data)} 条知识")
