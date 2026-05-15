"""
工具调用模块 - 支持外部API调用
功能：查天气、查物流、计算器、时间查询等
"""

import requests
import json
import re
import os
from datetime import datetime
from typing import Dict, List, Callable, Any
from logging_config import setup_logger
logger = setup_logger()


# 和风天气 API Key（免费版改用JWT认证，暂不可用）

# 天气英文描述 → 中文映射（wttr.in 返回英文，需翻译）
WEATHER_DESC_CN = {
    "sunny": "晴", "clear": "晴", "clear sky": "晴",
    "partly cloudy": "多云", "partly cloudy": "多云",
    "cloudy": "多云", "overcast": "阴", "overcast clouds": "阴",
    "mist": "薄雾", "fog": "雾", "freezing fog": "冻雾",
    "light rain": "小雨", "light rain shower": "小雨",
    "moderate rain": "中雨", "moderate rain at times": "中雨",
    "heavy rain": "大雨", "heavy rain at times": "大雨",
    "light drizzle": "小毛毛雨", "patchy light drizzle": "小毛毛雨",
    "patchy rain possible": "可能有雨", "patchy rain nearby": "附近有雨",
    "light snow": "小雪", "moderate snow": "中雪", "heavy snow": "大雪",
    "blizzard": "暴风雪", "blizzards": "暴风雪",
    "thunderstorm": "雷阵雨", "thunderstorms": "雷阵雨",
    "patchy light rain with thunder": "雷阵雨",
    "thundery outbreaks possible": "可能有雷阵雨",
    "light rain with thunder": "雷阵雨",
    "ice pellets": "冰粒", "light sleet": "小雨夹雪", "sleet": "雨夹雪",
    "haze": "霾",
}

# 风向英文 → 中文
WIND_DIR_CN = {
    "N": "北风", "NNE": "北东北风", "NE": "东北风", "ENE": "东东北风",
    "E": "东风", "ESE": "东东南风", "SE": "东南风", "SSE": "南东南风",
    "S": "南风", "SSW": "南西南风", "SW": "西南风", "WSW": "西西南风",
    "W": "西风", "WNW": "西西北风", "NW": "西北风", "NNW": "北西北风",
}


# 天气查询支持的城市坐标（供 detect_and_execute 和 query_weather 共用）
CITY_COORDS = {
    "广州": (23.13, 113.26),
    "北京": (39.90, 116.41),
    "上海": (31.23, 121.47),
    "深圳": (22.54, 114.06),
    "杭州": (30.27, 120.15),
    "成都": (30.57, 104.07),
    "武汉": (30.59, 114.31),
    "西安": (34.34, 108.94),
    "南京": (32.06, 118.78),
    "重庆": (29.56, 106.55),
    "天津": (39.08, 117.20),
    "苏州": (31.30, 120.60),
    "郑州": (34.75, 113.62),
    "长沙": (28.23, 112.94),
    "青岛": (36.07, 120.38),
    "沈阳": (41.80, 123.43),
    "济南": (36.67, 116.99),
    "合肥": (31.82, 117.23),
    "福州": (26.08, 119.30),
    "贵阳": (26.65, 106.63),
    "昆明": (25.05, 102.71),
    "哈尔滨": (45.76, 126.63),
    "厦门": (24.48, 118.09),
}


class ToolManager:
    """工具管理器 - 注册和管理所有可用工具"""
    
    def __init__(self):
        self.tools: Dict[str, Dict] = {}
        self._weather_cities = set()  # 天气查询支持的城市名
        self.register_default_tools()
    
    def register(self, name: str, description: str, func: Callable, params: Dict = None):
        """注册一个新工具"""
        self.tools[name] = {
            "name": name,
            "description": description,
            "function": func,
            "params": params or {}
        }
    
    def get_tool_descriptions(self) -> str:
        """获取所有工具的描述，用于提示词"""
        descriptions = []
        for name, tool in self.tools.items():
            desc = f"- {name}: {tool['description']}"
            descriptions.append(desc)
        return "\n".join(descriptions)
    
    def execute(self, tool_name: str, **kwargs) -> str:
        """执行指定工具"""
        if tool_name not in self.tools:
            return f"错误：未找到工具 '{tool_name}'"
        
        try:
            result = self.tools[tool_name]["function"](**kwargs)
            return result
        except Exception as e:
            return f"工具执行错误: {str(e)}"
    
    def detect_and_execute(self, user_message: str) -> tuple:
        """
        检测用户意图并执行相应工具
        返回: (是否匹配工具, 工具结果)
        """
        message = user_message.lower()
        
        # 1. 天气查询 - 包含"天气"关键词即可触发
        if '天气' in message:
            # 先去掉"天气"关键词，得到剩余部分
            remainder = message.replace('天气', '').strip()
            
            # 去掉已知的时间词和动词前缀（只去掉头部和尾部的）
            time_words = ['今天', '明天', '后天', '大后天', '现在', '目前']
            verb_words = ['帮我查一下', '帮我查', '帮我看一下', '帮我看',
                          '想查一下', '想知道', '我想知道',
                          '问一下', '问下',
                          '查一下', '查一查', '看一下', '看一眼',
                          '查', '看看', '看', '问问',
                          '的', '怎么样', '如何', '怎样']
            
            # 只去除头部或尾部的修饰词，不从中间挖字
            while True:
                cleaned = False
                for word in time_words + verb_words:
                    if remainder.startswith(word):
                        remainder = remainder[len(word):].strip()
                        cleaned = True
                        break
                    if remainder.endswith(word):
                        remainder = remainder[:-len(word)].strip()
                        cleaned = True
                        break
                if not cleaned:
                    break
            
            # 过滤掉空白和纯标点
            remainder = remainder.strip('，。？！、,.\s')
            
            # 如果剩余内容看起来像城市名（至少2个字符，或者是已知的单字城市简称），就用它；否则默认广州
            if len(remainder) >= 2 and not re.match(r'^[\W_]+$', remainder):
                matched_city = remainder
            else:
                matched_city = "广州"
            
            result = self.tools["weather"]["function"](matched_city)
            return True, result
        
        # 2. 物流查询
        express_patterns = [
            r'([A-Za-z0-9]{10,20})',  # 运单号格式
            r'查([A-Za-z0-9]{10,20})',
            r'物流([A-Za-z0-9]{10,20})',
            r'快递([A-Za-z0-9]{10,20})',
        ]
        for pattern in express_patterns:
            match = re.search(pattern, message)
            if match:
                tracking_num = match.group(1)
                # 验证可能是运单号（纯数字或字母数字混合，长度10-20）
                if re.match(r'^[A-Za-z0-9]{10,20}$', tracking_num):
                    result = self.tools["express"]["function"](tracking_num)
                    return True, result
        
        # 3. 时间查询
        time_patterns = [
            r'现在时间',
            r'当前时间',
            r'几点了',
            r'几点',
            r'今天日期',
            r'今天几号',
            r'今天的日期',
            r'今天是几号',
            r'今天是星期',
            r'今天星期几',
            r'什么日期',
            r'几月几号',
            r'哪天',
            r'什么时间',
        ]
        for pattern in time_patterns:
            if re.search(pattern, message):
                result = self.tools["datetime"]["function"]()
                return True, result
        
        # 4. 计算器
        calc_patterns = [
            r'计算\s*([\d\+\-\*\/\(\)\.\s]+)',
            r'([\d\s]+[\+\-\*\/][\d\s\+\-\*\/\(\)\.]+)',
        ]
        for pattern in calc_patterns:
            match = re.search(pattern, message)
            if match:
                expression = match.group(1).replace(' ', '')
                result = self.tools["calculator"]["function"](expression)
                return True, result
        
        # 5. IP查询
        ip_patterns = [
            r'我的ip',
            r'查询ip',
            r'ip地址',
        ]
        for pattern in ip_patterns:
            if re.search(pattern, message):
                result = self.tools["ip"]["function"]()
                return True, result
        
        return False, ""
    
    def register_default_tools(self):
        """注册默认工具"""
        
        # 1. 天气查询工具
        self.register(
            "weather",
            "查询指定城市的天气信息，参数：city（城市名，如'北京'、'广州'）",
            self.query_weather,
            {"city": "城市名称"}
        )
        
        # 2. 物流查询工具
        self.register(
            "express",
            "查询快递物流信息，参数：tracking_num（运单号）",
            self.query_express,
            {"tracking_num": "快递单号"}
        )
        
        # 3. 时间查询工具
        self.register(
            "datetime",
            "获取当前日期和时间",
            self.query_datetime
        )
        
        # 4. 计算器工具
        self.register(
            "calculator",
            "执行数学计算，参数：expression（数学表达式，如'1+2*3'）",
            self.calculate,
            {"expression": "数学表达式"}
        )
        
        # 5. IP查询工具
        self.register(
            "ip",
            "查询当前公网IP地址",
            self.query_ip
        )

    # ============ 工具实现 ============
    
    def _wttr_weather(self, city: str) -> str:
        """通过 wttr.in j1 格式获取天气，自动翻译为中文（含重试）"""
        for attempt in range(2):
            try:
                url = f"https://wttr.in/{city}?format=j1"
                resp = requests.get(url, timeout=10, headers={
                    "User-Agent": "curl/7.68.0",
                    "Accept-Language": "zh-CN,zh;q=0.9"
                })
                if resp.status_code != 200:
                    continue
                data = resp.json()
                cc = data.get("current_condition", [{}])[0]
                
                # 温度和体感温度
                temp = cc.get("temp_C", "--")
                feels = cc.get("FeelsLikeC", "--")
                humidity = cc.get("humidity", "--")
                
                # 天气描述（英文转中文）
                desc_list = cc.get("weatherDesc", [])
                desc_en = desc_list[0].get("value", "") if desc_list else ""
                desc_cn = WEATHER_DESC_CN.get(desc_en.lower(), desc_en)
                
                # 风向和风速
                wind_dir_en = cc.get("winddir16Point", "")
                wind_dir_cn = WIND_DIR_CN.get(wind_dir_en, wind_dir_en)
                wind_speed = cc.get("windspeedKmph", "--")
                wind = f"{wind_dir_cn} {wind_speed}km/h"
                
                # 能见度
                visibility = cc.get("visibility", "--")
                
                return (
                    f"【{city}天气】\n"
                    f"天气状况：{desc_cn}\n"
                    f"温度：{temp}°C（体感 {feels}°C）\n"
                    f"湿度：{humidity}%\n"
                    f"风力：{wind}\n"
                    f"能见度：{visibility}km"
                )
            except Exception:
                if attempt == 1:
                    import traceback
                    logger.error(f"天气查询失败 city={city}: {traceback.format_exc()}")
        return ""
    
    def query_weather(self, city: str) -> str:
        """查询天气 - wttr.in（j1格式+中文翻译），备用 open-meteo"""
        # 只去掉尾部的行政区划后缀，不影响城市名中间的字（如"市桥"不会被误处理）
        city_clean = city.strip()
        for suffix in ["省", "市", "区", "县", "镇", "乡"]:
            if city_clean.endswith(suffix):
                city_clean = city_clean[:-len(suffix)]
                break
        
        # 方案1：wttr.in j1格式（支持中英文城市名，数据完整）
        result = self._wttr_weather(city_clean)
        if result:
            return result
        
        # 方案2：open-meteo.com（备用，通过经纬度查询）
        coords = CITY_COORDS.get(city_clean)
        if coords:
            try:
                lat, lon = coords
                url = (
                    f"https://api.open-meteo.com/v1/forecast"
                    f"?latitude={lat}&longitude={lon}"
                    f"&current=temperature_2m,relative_humidity_2m,weathercode,windspeed_10m"
                    f"&timezone=Asia/Shanghai"
                )
                resp = requests.get(url, timeout=8)
                if resp.status_code == 200:
                    d = resp.json().get("current", {})
                    temp = d.get("temperature_2m", "--")
                    humidity = d.get("relative_humidity_2m", "--")
                    wind = d.get("windspeed_10m", "--")
                    wcode = d.get("weathercode", 0)
                    
                    wmo_map = {
                        0: "晴", 1: "晴转多云", 2: "多云", 3: "阴",
                        45: "雾", 48: "冻雾",
                        51: "小毛毛雨", 53: "毛毛雨", 55: "大毛毛雨",
                        61: "小雨", 63: "中雨", 65: "大雨",
                        71: "小雪", 73: "中雪", 75: "大雪",
                        80: "阵雨", 81: "中阵雨", 82: "强阵雨",
                        95: "雷阵雨", 99: "雷暴冰雹",
                    }
                    condition = wmo_map.get(wcode, f"天气代码{wcode}")
                    
                    return (
                        f"【{city}天气】\n"
                        f"天气状况：{condition}\n"
                        f"温度：{temp}°C\n"
                        f"湿度：{humidity}%\n"
                        f"风速：{wind}km/h"
                    )
            except Exception:
                pass
        
        # 全部失败
        return f"【{city}天气】\n暂时无法获取天气信息，网络连接可能不稳定，请稍后重试。"
    
    def query_express(self, tracking_num: str) -> str:
        """查询物流 - 使用快递100等免费接口"""
        try:
            # 使用快递100的免费查询接口
            url = f"https://www.kuaidi100.com/query?type=auto&postid={tracking_num}"
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
            response = requests.get(url, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get("status") == "200" and data.get("data"):
                    info = data["data"]
                    company = info.get("com", "未知快递公司")
                    state = info.get("state", "未知")
                    
                    # 物流状态映射
                    state_map = {
                        "0": "运输中",
                        "1": "已揽收",
                        "2": "疑难件",
                        "3": "已签收",
                        "4": "已退签",
                        "5": "派送中",
                        "6": "退回中",
                        "7": "转投中"
                    }
                    state_text = state_map.get(state, "未知状态")
                    
                    # 获取最新物流信息
                    traces = info.get("data", [])
                    if traces:
                        latest = traces[0]
                        time = latest.get("time", "")
                        context = latest.get("context", "")
                        
                        result = f"【物流查询】\n快递公司：{company}\n运单号：{tracking_num}\n当前状态：{state_text}\n\n最新动态：\n{time}\n{context}"
                        
                        # 显示最近3条记录
                        if len(traces) > 1:
                            result += "\n\n近期记录："
                            for trace in traces[1:min(3, len(traces))]:
                                result += f"\n{trace.get('time', '')}\n{trace.get('context', '')}"
                        
                        return result
                    else:
                        return f"【物流查询】\n快递公司：{company}\n运单号：{tracking_num}\n状态：{state_text}\n\n暂无详细物流信息"
                else:
                    return f"【物流查询】\n运单号：{tracking_num}\n状态：未找到该运单信息\n\n可能原因：\n1. 运单号输入错误\n2. 快递单尚未录入系统\n3. 该快递公司暂不支持查询"
            else:
                return f"【物流查询】\n查询失败，请稍后重试。"
                
        except Exception as e:
            return f"查询物流时出错：{str(e)}\n\n您可以访问 https://www.kuaidi100.com/ 手动查询。"
    
    def query_datetime(self) -> str:
        """查询当前时间"""
        now = datetime.now()
        weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
        weekday = weekdays[now.weekday()]
        
        result = f"【当前时间】\n"
        result += f"日期：{now.strftime('%Y年%m月%d日')}\n"
        result += f"时间：{now.strftime('%H:%M:%S')}\n"
        result += f"星期：{weekday}"
        
        return result
    
    def calculate(self, expression: str) -> str:
        """安全计算器"""
        try:
            # 只允许数字和基本运算符
            allowed_chars = set('0123456789+-*/.() ')
            if not all(c in allowed_chars for c in expression):
                return "计算错误：表达式包含非法字符"
            
            # 使用eval计算（已做安全过滤）
            result = eval(expression)
            return f"【计算结果】\n{expression} = {result}"
        except Exception as e:
            return f"计算错误：{str(e)}"
    
    def query_ip(self) -> str:
        """查询公网IP"""
        try:
            # 使用 ip.sb 免费接口
            response = requests.get("https://api.ip.sb/geoip", timeout=10)
            if response.status_code == 200:
                data = response.json()
                ip = data.get("ip", "未知")
                country = data.get("country", "未知")
                region = data.get("region", "未知")
                city = data.get("city", "未知")
                isp = data.get("isp", "未知")
                
                return f"【IP地址信息】\nIP地址：{ip}\n国家/地区：{country}\n省份：{region}\n城市：{city}\n运营商：{isp}"
            else:
                # 备用接口
                response = requests.get("https://httpbin.org/ip", timeout=10)
                if response.status_code == 200:
                    ip = response.json().get("origin", "未知")
                    return f"【IP地址信息】\nIP地址：{ip}"
                return "查询IP失败，请稍后重试"
        except Exception as e:
            return f"查询IP时出错：{str(e)}"


# 全局工具管理器实例
tool_manager = ToolManager()


def detect_tool_use(user_message: str) -> tuple:
    """
    检测用户是否需要调用工具
    返回: (是否需要工具, 工具执行结果)
    """
    return tool_manager.detect_and_execute(user_message)


if __name__ == "__main__":
    # 测试
    print("=== 工具测试 ===")
    
    # 测试天气
    print("\n1. 天气查询测试：")
    print(tool_manager.query_weather("广州"))
    
    # 测试时间
    print("\n2. 时间查询测试：")
    print(tool_manager.query_datetime())
    
    # 测试计算
    print("\n3. 计算器测试：")
    print(tool_manager.calculate("123 + 456 * 2"))
    
    # 测试IP
    print("\n4. IP查询测试：")
    print(tool_manager.query_ip())
