"""
工作流自动化模块 - 自动完成一系列任务
功能：定义工作流、自动执行、条件判断、生成报告
"""

import json
import re
from datetime import datetime
from typing import Dict, List, Any, Callable, Optional
from tools import tool_manager
from logging_config import setup_logger
logger = setup_logger()

# 工作流注册表
WORKFLOWS: Dict[str, Dict] = {}

# 预定义工作流模板
WORKFLOW_TEMPLATES = {
    "daily_report": {
        "name": "生成日报",
        "description": "根据你口述的内容，AI帮你生成正式日报",
        "steps": [
            {"id": "step1", "type": "input", "prompt": "📝 请简单说说今天做了什么（随便说就行，比如：\n- 跟张总开了产品讨论会\n- 修复了登录页面的bug\n- 写了接口文档的前半部分\n\n也可以加上明天计划、遇到的问题等）：", "output": "user_content"},
            {"id": "step2", "type": "tool", "tool": "get_current_time", "output": "current_time"},
            {"id": "step3", "type": "llm_generate", "prompt_key": "user_content", "system": "你是广州市艾威航空科技股份有限公司的AI助手。请将用户口述的今日工作内容，整理成一份正式的每日工作报告。\n\n要求：\n1. 语言规范、简洁专业\n2. 分为\"今日完成\"\"遇到问题\"\"明日计划\"三个板块（没有的可写\"暂无\"）\n3. 每条工作用一句话概括，开头用序号\n4. 开头加上日期\n5. 不要编造用户没提到的工作内容\n6. 控制在200字以内", "output": "report"},
            {"id": "step4", "type": "return", "value": "{report}"}
        ]
    },
    "weekly_report": {
        "name": "生成周报",
        "description": "根据你口述的内容，AI帮你生成正式周报",
        "steps": [
            {"id": "step1", "type": "input", "prompt": "📝 请说说本周的工作情况（随便说就行，比如：\n- 完成了数字员工的向量搜索功能\n- 周三开了部门例会，讨论了下周排期\n- 还没来得及做的：接口文档、单元测试\n\n也可以加上下周计划、需要的支持等）：", "output": "user_content"},
            {"id": "step2", "type": "tool", "tool": "get_current_time", "output": "current_time"},
            {"id": "step3", "type": "llm_generate", "prompt_key": "user_content", "system": "你是广州市艾威航空科技股份有限公司的AI助手。请将用户口述的本周工作内容，整理成一份正式的每周工作报告。\n\n要求：\n1. 语言规范、简洁专业\n2. 分为\"本周完成\"\"遇到问题\"\"下周计划\"三个板块\n3. 每条工作用一句话概括，开头用序号\n4. 开头加上日期范围（本周一到周五）\n5. 不要编造用户没提到的工作内容\n6. 控制在300字以内", "output": "report"},
            {"id": "step4", "type": "return", "value": "{report}"}
        ]
    },
    "meeting_prepare": {
        "name": "会议准备",
        "description": "AI帮你准备会议所需信息",
        "steps": [
            {"id": "step1", "type": "tool", "tool": "get_current_time", "output": "current_time"},
            {"id": "step2", "type": "input", "prompt": "📝 请简单说说会议信息，比如：\n- 什么会议（产品评审、周例会、客户对接…）\n- 大概几点\n- 有什么需要准备的", "output": "user_content"},
            {"id": "step3", "type": "llm_generate", "prompt_key": "user_content", "system": "你是广州市艾威航空科技股份有限公司的AI助手。请根据用户提供的会议信息，生成一份会议准备清单。\n\n要求：\n1. 整理出清晰的会议基本信息\n2. 列出3-5条需要准备的待办事项（用□符号）\n3. 如果用户提到具体内容，据此展开；没提到的给通用建议\n4. 语言简洁专业\n5. 控制在150字以内", "output": "checklist"},
            {"id": "step4", "type": "return", "value": "{checklist}"}
        ]
    },
    "travel_plan": {
        "name": "出差规划",
        "description": "AI帮你规划详细出差行程",
        "steps": [
            {"id": "step1", "type": "input", "prompt": "📝 请说说出差信息，比如：\n- 去哪个城市\n- 几天/什么时间\n- 出差目的（拜访客户、参展、培训…）\n- 其他特殊需求", "output": "user_content"},
            {"id": "step2", "type": "tool", "tool": "get_weather", "input": {"city": "{destination}"}, "output": "weather"},
            {"id": "step3", "type": "llm_generate", "prompt_key": "user_content", "system": "你是广州市艾威航空科技股份有限公司的AI助手。请根据用户提供的出差信息，生成一份详细的出差行程规划。\n\n要求：\n1. 整理出差基本信息（目的地、时间、目的）\n2. 按时间线列出行程安排（出发→到达→工作→返程）\n3. 列出行李清单和注意事项\n4. 如果有天气信息，结合天气给出穿衣建议\n5. 语言简洁实用\n6. 控制在300字以内", "output": "plan"},
            {"id": "step4", "type": "return", "value": "{plan}"}
        ]
    },
    "gen_ppt": {
        "name": "生成PPT",
        "description": "根据主题生成专业格式的PPT演示文稿",
        "steps": [
            {"id": "step1", "type": "input", "prompt": "请输入 PPT 的主题/标题：", "output": "ppt_title"},
            {"id": "step2", "type": "input", "prompt": "请输入 PPT 内容要点（每行一个要点）：\n示例：\n## 第一部分\n- 要点1\n- 要点2\n## 第二部分\n- 要点3\n\n（也可以直接描述内容，我会帮你整理）", "output": "ppt_content"},
            {"id": "step3", "type": "api_call", "api": "generate_ppt", "params": {"title": "{ppt_title}", "content": "{ppt_content}"}, "output": "ppt_result"},
            {"id": "step4", "type": "return", "value": "{ppt_result}"}
        ]
    },
    "gen_docx": {
        "name": "生成Word文档",
        "description": "根据主题和内容生成Word文档",
        "steps": [
            {"id": "step1", "type": "input", "prompt": "请输入文档标题：", "output": "doc_title"},
            {"id": "step2", "type": "input", "prompt": "请输入文档正文内容：\n（支持 ## 标记章节标题，- 标记要点）", "output": "doc_content"},
            {"id": "step3", "type": "api_call", "api": "generate_docx", "params": {"title": "{doc_title}", "content": "{doc_content}"}, "output": "doc_result"},
            {"id": "step4", "type": "return", "value": "{doc_result}"}
        ]
    }
}


class WorkflowEngine:
    """工作流引擎 - 执行工作流"""
    
    def __init__(self):
        self.context: Dict[str, Any] = {}  # 工作流执行上下文
        self.tool_registry = {
            "get_current_time": self._get_current_time,
            "get_weather": self._get_weather,
            "calculate": self._calculate,
        }
    
    def _get_current_time(self) -> str:
        """获取当前时间"""
        now = datetime.now()
        return now.strftime("%Y年%m月%d日 %H:%M:%S")
    
    def _get_weather(self, city: str = "广州") -> str:
        """获取天气"""
        try:
            result = tool_manager.query_weather(city)
            return result
        except Exception as e:
            return f"无法获取{city}天气信息"
    
    def _calculate(self, expression: str) -> str:
        """计算表达式"""
        try:
            # 安全计算，只允许基本运算
            allowed_chars = set('0123456789+-*/.() ')
            if all(c in allowed_chars for c in expression):
                result = eval(expression)
                return str(result)
            else:
                return "表达式包含非法字符"
        except Exception as e:
            return f"计算错误：{str(e)}"
    
    def execute_step(self, step: Dict, user_input: str = "") -> tuple:
        """
        执行单个步骤
        返回: (是否完成, 结果, 是否需要用户输入)
        """
        step_type = step.get("type", "")
        
        if step_type == "tool":
            # 执行工具调用
            tool_name = step.get("tool", "")
            tool_input = step.get("input", {})
            output_key = step.get("output", "result")
            
            # 替换变量
            processed_input = {}
            for key, value in tool_input.items():
                if isinstance(value, str) and "{" in value:
                    # 替换上下文变量
                    for ctx_key, ctx_value in self.context.items():
                        value = value.replace(f"{{{ctx_key}}}", str(ctx_value))
                processed_input[key] = value
            
            # 调用工具
            if tool_name in self.tool_registry:
                if processed_input:
                    result = self.tool_registry[tool_name](**processed_input)
                else:
                    result = self.tool_registry[tool_name]()
                self.context[output_key] = result
            
            return False, None, False
        
        elif step_type == "input":
            # 需要用户输入
            prompt = step.get("prompt", "请输入：")
            output_key = step.get("output", "input_value")
            
            if user_input:
                self.context[output_key] = user_input
                return False, None, False
            else:
                return False, prompt, True  # 需要用户输入
        
        elif step_type == "generate":
            # 生成内容（模板替换）
            template = step.get("template", "")
            output_key = step.get("output", "generated")
            
            # 替换模板变量
            result = template
            for key, value in self.context.items():
                result = result.replace(f"{{{key}}}", str(value))
            
            self.context[output_key] = result
            return False, None, False
        
        elif step_type == "llm_generate":
            # 调用LLM生成内容（智能润色）
            prompt_key = step.get("prompt_key", "")
            system_prompt = step.get("system", "请将以下内容整理成规范的格式，语言简洁专业。")
            output_key = step.get("output", "generated")
            
            user_input = self.context.get(prompt_key, "")
            if not user_input.strip():
                self.context[output_key] = "（未提供内容，无法生成）"
                return False, None, False
            
            try:
                from main import call_llm_with_context
                result = call_llm_with_context(user_input, "", [])
                # 如果LLM返回为空，降级为原文
                self.context[output_key] = result.strip() if result and result.strip() else user_input
            except Exception as e:
                # LLM调用失败时降级：用原文作为输出
                logger.warning(f"工作流LLM生成失败，降级使用原文: {e}")
                self.context[output_key] = user_input
            return False, None, False
        
        elif step_type == "condition":
            # 条件判断
            condition = step.get("condition", "")
            true_step = step.get("true_step", "")
            false_step = step.get("false_step", "")
            
            # 简单条件判断
            condition_result = self._evaluate_condition(condition)
            next_step = true_step if condition_result else false_step
            
            return False, None, False, next_step
        
        elif step_type == "api_call":
            # 调用文档生成API
            api_name = step.get("api", "")
            params_template = step.get("params", {})
            output_key = step.get("output", "result")

            # 替换参数变量
            processed_params = {}
            for key, value in params_template.items():
                if isinstance(value, str) and "{" in value:
                    for ctx_key, ctx_value in self.context.items():
                        value = value.replace(f"{{{ctx_key}}}", str(ctx_value))
                processed_params[key] = value

            # 调用对应API
            import requests, json
            api_base = "http://127.0.0.1:8008"
            result_text = "API调用失败"
            
            if api_name == "generate_ppt":
                try:
                    r = requests.post(f"{api_base}/generate/ppt", json={
                        "title": processed_params.get("title", ""),
                        "content": processed_params.get("content", "")
                    }, timeout=30)
                    data = r.json()
                    if data.get("success"):
                        filename = data.get("filename", "")
                        filepath = data.get("file_path", "")
                        slide_count = data.get("slide_count", 0)
                        result_text = f"PPT 生成成功！\n\n📄 文件名：{filename}\n📊 页数：{slide_count}页\n\n下载地址：/generate/download/{filename}"
                    else:
                        result_text = f"PPT 生成失败：{data.get('message', '未知错误')}"
                except Exception as e:
                    result_text = f"PPT 生成异常：{str(e)}"
                    
            elif api_name == "generate_docx":
                try:
                    r = requests.post(f"{api_base}/generate/docx", json={
                        "title": processed_params.get("title", ""),
                        "content": processed_params.get("content", "")
                    }, timeout=30)
                    data = r.json()
                    if data.get("success"):
                        filename = data.get("filename", "")
                        result_text = f"Word 文档生成成功！\n\n📄 文件名：{filename}\n\n下载地址：/generate/download/{filename}"
                    else:
                        result_text = f"Word 生成失败：{data.get('message', '未知错误')}"
                except Exception as e:
                    result_text = f"Word 生成异常：{str(e)}"

            self.context[output_key] = result_text
            return False, None, False

        elif step_type == "return":
            # 返回结果
            value = step.get("value", "")
            
            # 替换变量
            for key, ctx_value in self.context.items():
                value = value.replace(f"{{{key}}}", str(ctx_value))
            
            return True, value, False
        
        return False, None, False
    
    def _evaluate_condition(self, condition: str) -> bool:
        """评估条件表达式"""
        try:
            # 替换上下文变量
            for key, value in self.context.items():
                condition = condition.replace(f"{{{key}}}", f"'{value}'")
            
            # 安全评估
            result = eval(condition, {"__builtins__": {}}, {})
            return bool(result)
        except:
            return False
    
    def execute_workflow(self, workflow_id: str, user_input: str = "") -> Dict:
        """
        执行工作流
        返回: {"status": "completed|waiting_input", "result": "", "prompt": ""}
        """
        if workflow_id not in WORKFLOW_TEMPLATES:
            return {"status": "error", "result": f"工作流 '{workflow_id}' 不存在"}
        
        workflow = WORKFLOW_TEMPLATES[workflow_id]
        steps = workflow.get("steps", [])
        
        # 获取当前步骤索引（从上下文中恢复）
        current_step_idx = self.context.get("_current_step", 0)
        
        while current_step_idx < len(steps):
            step = steps[current_step_idx]
            
            is_completed, result, need_input = self.execute_step(step, user_input)
            
            if need_input:
                # 需要用户输入，保存状态并返回
                self.context["_current_step"] = current_step_idx
                return {
                    "status": "waiting_input",
                    "prompt": result,
                    "workflow_id": workflow_id
                }
            
            if is_completed:
                # 工作流完成
                self.context = {}  # 清空上下文
                return {
                    "status": "completed",
                    "result": result,
                    "workflow_name": workflow.get("name", workflow_id)
                }
            
            current_step_idx += 1
            self.context["_current_step"] = current_step_idx
            user_input = ""  # 清空用户输入，继续下一步
        
        # 所有步骤执行完毕但没有return
        self.context = {}
        return {"status": "completed", "result": "工作流执行完毕"}


# 全局工作流引擎实例
workflow_engine = WorkflowEngine()


def detect_workflow_request(user_message: str) -> tuple:
    """
    检测用户是否想启动工作流
    返回: (是否匹配, 工作流ID, 工作流名称)
    """
    message = user_message.lower().strip()
    
    # 工作流关键词映射
    workflow_keywords = {
        "daily_report": ["日报", "写日报", "生成日报", "daily report"],
        "weekly_report": ["周报", "写周报", "生成周报", "weekly report", "zhoubao"],
        "meeting_prepare": ["会议准备", "开会", "会议清单", "meeting"],
        "travel_plan": ["出差", "旅行计划", "出行规划", "travel"],
        "gen_ppt": ["ppt", "生成ppt", "做个ppt", "制作ppt", "演示文稿", "幻灯片", "powerpoint"],
        "gen_docx": ["word", "生成word", "做个word", "生成文档", "制作文档", "docx", "word文档"],
    }
    
    for workflow_id, keywords in workflow_keywords.items():
        for keyword in keywords:
            if keyword in message:
                workflow = WORKFLOW_TEMPLATES.get(workflow_id, {})
                return True, workflow_id, workflow.get("name", workflow_id)
    
    return False, None, None


def list_available_workflows() -> str:
    """列出所有可用的工作流"""
    result = "【可用工作流】\n\n"
    for workflow_id, workflow in WORKFLOW_TEMPLATES.items():
        result += f"📋 {workflow.get('name', workflow_id)}\n"
        result += f"   说明：{workflow.get('description', '无')}\n"
        result += f"   触发词：{', '.join(list(WORKFLOW_KEYWORDS.get(workflow_id, []))[:3])}\n\n"
    return result.strip()


# 反向查找关键词（用于list_available_workflows）
WORKFLOW_KEYWORDS = {
    "daily_report": ["日报", "写日报", "生成日报"],
    "weekly_report": ["周报", "写周报", "生成周报"],
    "meeting_prepare": ["会议准备", "开会", "会议清单"],
    "travel_plan": ["出差", "旅行计划", "出行规划"],
    "gen_ppt": ["ppt", "生成PPT", "做个PPT"],
    "gen_docx": ["word", "生成Word", "做个Word"],
}


def execute_workflow(workflow_id: str, user_input: str = "") -> Dict:
    """
    执行工作流的入口函数
    """
    return workflow_engine.execute_workflow(workflow_id, user_input)
