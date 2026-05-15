"""
AI 数字员工 CLI - 命令行交互工具
用法：
    python cli.py chat "你们航行灯有什么型号"
    python cli.py weather 广州
    python cli.py workflow daily_report
    python cli.py tools
    python cli.py agents
    python cli.py interactive
"""

import sys
import os
import json
import requests
import argparse

# 默认服务地址
BASE_URL = os.getenv("DIGITAL_EMPLOYEE_URL", "http://localhost:8008")


def api_get(path: str) -> dict:
    """GET 请求"""
    try:
        resp = requests.get(f"{BASE_URL}{path}", timeout=10)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.ConnectionError:
        print(f"❌ 无法连接到服务 {BASE_URL}，请先启动服务")
        sys.exit(1)
    except Exception as e:
        print(f"❌ 请求失败: {e}")
        return {}


def api_post(path: str, data: dict = None) -> dict:
    """POST 请求"""
    try:
        resp = requests.post(f"{BASE_URL}{path}", json=data, timeout=30)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.ConnectionError:
        print(f"❌ 无法连接到服务 {BASE_URL}，请先启动服务")
        sys.exit(1)
    except Exception as e:
        print(f"❌ 请求失败: {e}")
        return {}


def cmd_chat(args):
    """发送消息并获取回复"""
    message = args.message
    session_id = args.session or "cli_session"
    
    print(f"🤖 你: {message}")
    print("🤖 AI: ", end="", flush=True)
    
    if args.stream:
        # 流式输出
        try:
            resp = requests.post(
                f"{BASE_URL}/chat/stream",
                json={
                    "message": message,
                    "session_id": session_id,
                    "device_id": "cli"
                },
                stream=True,
                timeout=(10, 120)
            )
            
            full_reply = ""
            for line in resp.iter_lines():
                if not line:
                    continue
                line = line.decode("utf-8", errors="replace").strip()
                if not line.startswith("data: "):
                    continue
                data_str = line[6:]
                if data_str.strip() == "[DONE]":
                    break
                try:
                    chunk = json.loads(data_str)
                    if chunk.get("done"):
                        source = chunk.get("source", "llm")
                        print(f"\n   [来源: {source}]")
                    elif chunk.get("token"):
                        print(chunk["token"], end="", flush=True)
                        full_reply += chunk["token"]
                except json.JSONDecodeError:
                    continue
        except Exception as e:
            print(f"\n❌ 流式请求失败: {e}")
    else:
        # 普通输出
        result = api_post("/chat", {
            "message": message,
            "session_id": session_id,
            "device_id": "cli"
        })
        reply = result.get("reply", "无回复")
        source = result.get("source", "unknown")
        print(reply)
        print(f"   [来源: {source}]")


def cmd_weather(args):
    """查询天气"""
    city = args.city or "广州"
    message = f"{city}天气"
    
    print(f"🌤️  查询 {city} 天气...")
    result = api_post("/chat", {
        "message": message,
        "session_id": "cli_weather",
        "device_id": "cli"
    })
    reply = result.get("reply", "查询失败")
    print(reply)


def cmd_workflow(args):
    """执行工作流"""
    workflow_name = args.name
    
    # 工作流名称映射
    workflow_map = {
        "daily": "日报",
        "daily_report": "日报",
        "weekly": "周报",
        "weekly_report": "周报",
        "meeting": "会议准备",
        "meeting_prepare": "会议准备",
        "travel": "出差",
        "travel_plan": "出差",
        "ppt": "PPT",
        "gen_ppt": "PPT",
        "word": "Word",
        "gen_docx": "Word",
    }
    
    # 支持中文直接输入
    if workflow_name in workflow_map:
        trigger = workflow_map[workflow_name]
    else:
        trigger = workflow_name
    
    print(f"⚡ 启动工作流: {trigger}")
    print("-" * 40)
    
    # 第一轮：触发工作流
    result = api_post("/chat", {
        "message": trigger,
        "session_id": "cli_workflow",
        "device_id": "cli"
    })
    
    reply = result.get("reply", "")
    source = result.get("source", "")
    
    if source == "workflow_input":
        # 工作流需要输入
        print(f"🤖 AI: {reply}")
        print("-" * 40)
        
        # 交互式输入
        while True:
            user_input = input("📝 你: ").strip()
            if user_input.lower() in ["quit", "exit", "q", "退出"]:
                print("已退出工作流")
                break
            
            result = api_post("/chat", {
                "message": user_input,
                "session_id": "cli_workflow",
                "device_id": "cli"
            })
            
            reply = result.get("reply", "")
            source = result.get("source", "")
            
            print(f"🤖 AI: {reply}")
            
            if source == "workflow":
                # 工作流完成
                print("-" * 40)
                print("✅ 工作流完成")
                break
    else:
        print(f"🤖 AI: {reply}")
        if source == "workflow":
            print("-" * 40)
            print("✅ 工作流完成")


def cmd_tools(args):
    """查看可用工具"""
    result = api_get("/tools")
    tools = result.get("tools", [])
    count = result.get("count", 0)
    
    print(f"🔧 可用工具 ({count} 个)")
    print("-" * 40)
    for tool in tools:
        print(f"  📌 {tool['name']}")
        print(f"     {tool['description']}")
        print()


def cmd_agents(args):
    """查看可用 Agent"""
    result = api_get("/agents")
    agents = result.get("agents", [])
    summary = result.get("summary_agent", {})
    
    print(f"🤖 可用 Agent ({len(agents)} 个专业 + 1 个汇总)")
    print("-" * 40)
    for agent in agents:
        print(f"  🧠 {agent['name']}")
        print(f"     {agent['description']}")
        print()
    print(f"  📋 {summary['name']}")
    print(f"     {summary['description']}")


def cmd_classify(args):
    """测试意图分类"""
    message = args.message
    
    print(f"🔍 分析意图: {message}")
    print("-" * 40)
    
    result = api_post("/agents/classify", {"message": message})
    
    main_intent = result.get("main_intent", "unknown")
    all_intents = result.get("all_intents", [])
    confidence = result.get("confidence", 0)
    use_multi = result.get("use_multi_agent", False)
    
    print(f"  主意图: {main_intent}")
    print(f"  所有意图: {', '.join(all_intents)}")
    print(f"  置信度: {confidence:.0%}")
    print(f"  多Agent: {'是 ✅' if use_multi else '否 ❌'}")


def cmd_interactive(args):
    """交互式对话模式"""
    print("=" * 40)
    print("🤖 AI 数字员工 - 交互模式")
    print("   输入消息开始对话")
    print("   输入 /quit 退出")
    print("   输入 /clear 清空对话")
    print("=" * 40)
    print()
    
    session_id = "cli_interactive"
    
    while True:
        try:
            user_input = input("🧑 你: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n👋 再见！")
            break
        
        if not user_input:
            continue
        
        if user_input.lower() in ["/quit", "/exit", "/q", "退出"]:
            print("👋 再见！")
            break
        
        if user_input.lower() == "/clear":
            print("🗑️  对话已清空")
            continue
        
        if user_input.lower() == "/help":
            print("  /clear  - 清空对话")
            print("  /quit   - 退出")
            print("  /help   - 显示帮助")
            continue
        
        # 流式输出
        print("🤖 AI: ", end="", flush=True)
        try:
            resp = requests.post(
                f"{BASE_URL}/chat/stream",
                json={
                    "message": user_input,
                    "session_id": session_id,
                    "device_id": "cli"
                },
                stream=True,
                timeout=(10, 120)
            )
            
            for line in resp.iter_lines():
                if not line:
                    continue
                line = line.decode("utf-8", errors="replace").strip()
                if not line.startswith("data: "):
                    continue
                data_str = line[6:]
                if data_str.strip() == "[DONE]":
                    break
                try:
                    chunk = json.loads(data_str)
                    if chunk.get("done"):
                        source = chunk.get("source", "llm")
                        print(f"\n   [来源: {source}]")
                    elif chunk.get("token"):
                        print(chunk["token"], end="", flush=True)
                except json.JSONDecodeError:
                    continue
        except Exception as e:
            print(f"\n❌ 请求失败: {e}")
        
        print()


def main():
    parser = argparse.ArgumentParser(
        description="🤖 AI 数字员工 CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python cli.py chat "你们航行灯有什么型号"
  python cli.py weather 广州
  python cli.py workflow daily
  python cli.py workflow ppt
  python cli.py tools
  python cli.py agents
  python cli.py classify "AWMB3K的价格"
  python cli.py interactive
        """
    )
    
    parser.add_argument(
        "--url",
        default=BASE_URL,
        help=f"服务地址 (默认: {BASE_URL})"
    )
    
    subparsers = parser.add_subparsers(dest="command", help="可用命令")
    
    # chat 命令
    chat_parser = subparsers.add_parser("chat", help="发送消息")
    chat_parser.add_argument("message", help="要发送的消息")
    chat_parser.add_argument("-s", "--session", help="会话 ID")
    chat_parser.add_argument("--stream", action="store_true", default=True, help="流式输出（默认开启）")
    chat_parser.set_defaults(func=cmd_chat)
    
    # weather 命令
    weather_parser = subparsers.add_parser("weather", help="查询天气")
    weather_parser.add_argument("city", nargs="?", default="广州", help="城市名")
    weather_parser.set_defaults(func=cmd_weather)
    
    # workflow 命令
    workflow_parser = subparsers.add_parser("workflow", help="执行工作流")
    workflow_parser.add_argument("name", help="工作流名称 (daily/weekly/meeting/travel/ppt/word)")
    workflow_parser.set_defaults(func=cmd_workflow)
    
    # tools 命令
    tools_parser = subparsers.add_parser("tools", help="查看可用工具")
    tools_parser.set_defaults(func=cmd_tools)
    
    # agents 命令
    agents_parser = subparsers.add_parser("agents", help="查看可用 Agent")
    agents_parser.set_defaults(func=cmd_agents)
    
    # classify 命令
    classify_parser = subparsers.add_parser("classify", help="测试意图分类")
    classify_parser.add_argument("message", help="要分析的消息")
    classify_parser.set_defaults(func=cmd_classify)
    
    # interactive 命令
    interactive_parser = subparsers.add_parser("interactive", help="交互式对话模式")
    interactive_parser.set_defaults(func=cmd_interactive)
    
    args = parser.parse_args()
    
    # 更新全局 BASE_URL
    global BASE_URL
    BASE_URL = args.url
    
    if not args.command:
        parser.print_help()
        return
    
    args.func(args)


if __name__ == "__main__":
    main()
