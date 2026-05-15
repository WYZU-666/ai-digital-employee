# AI Digital Employee - Multi-Agent Collaboration Platform

A multi-agent AI assistant for enterprise customer service, featuring intelligent knowledge retrieval, tool calling, workflow automation, and multi-agent collaboration.

## ✨ Features

### 🤖 Multi-Agent Collaboration (Core Highlight)
- **Router Agent**: Intent recognition and task routing
- **4 Specialized Agents**: Product / HR / Tech / Business
- **Summary Agent**: Consolidates multiple agent responses
- **Long-chain Reasoning**: Fault diagnosis chain, procurement workflow

### 📚 Knowledge Base
- Vector search (ChromaDB) + keyword routing + LLM二次过滤
- PDF/Word document upload and parsing
- Knowledge deduplication

### 🔧 Tool Calling
- Weather query, logistics tracking, calculator, IP lookup

### ⚡ Workflow Engine
- Daily/Weekly report, Meeting prep, Travel planning
- PPT/Word document generation
- Multi-step interactive workflows

### 💬 Smart Chat
- SSE streaming responses
- Multi-turn context understanding
- Conversation summary compression
- Voice input (Web Speech API)
- Dark/Light theme

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- SiliconFlow API Key (free at https://siliconflow.cn)

### Installation

```bash
# Clone the repository
git clone https://github.com/WYZU-666/ai-employee.git
cd ai-employee

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env and fill in your API keys

# Initialize database
python init_database.py

# Start the server
python main.py
```

Open http://localhost:8008 in your browser.

### CLI Mode

```bash
# Interactive chat
python cli.py interactive

# Single query
python cli.py chat "What products do you offer?"

# Execute workflow
python cli.py workflow daily

# Test intent classification
python cli.py classify "Product price and after-sales"
```

## 🏗️ Architecture

```
User Input
    ↓
Router Agent (Intent Recognition)
    ↓
┌────────────────────────────┐
│ Single Intent → Single Agent │
│ Multi Intent → Parallel Agents │
└────────────────────────────┘
    ↓
Summary Agent (Consolidation)
    ↓
Final Response
```

## 📁 Project Structure

```
├── main.py              # Main application (FastAPI)
├── cli.py               # CLI tool
├── agents/              # Multi-Agent module
│   ├── router.py        # Intent recognition
│   ├── orchestrator.py  # Agent orchestrator
│   ├── product_agent.py # Product Agent
│   ├── hr_agent.py      # HR Agent
│   ├── tech_agent.py    # Tech Agent
│   ├── business_agent.py# Business Agent
│   └── summarizer.py    # Summary Agent
├── workflow.py          # Workflow engine
├── tools.py             # Tool calling (weather, logistics, etc.)
├── vector_store.py      # Vector database operations
├── document_parser.py   # PDF/Word parsing
├── doc_generator.py     # PPT/Word generation
├── database.py          # SQLite operations
├── config.py            # Configuration
├── static/              # Frontend (HTML/CSS/JS)
└── .env.example         # Environment template
```

## ⚙️ Configuration

Copy `.env.example` to `.env` and configure:

| Variable | Required | Description |
|----------|----------|-------------|
| `SILICONFLOW_API_KEY` | ✅ | SiliconFlow API Key |
| `ADMIN_PASSWORD` | ✅ | Admin panel password |
| `AMAP_KEY` | ⬚ | AMap API Key (for navigation) |
| `MODEL_NAME` | ⬚ | LLM model (default: DeepSeek-V3) |

## 📖 Documentation

See [使用说明.md](使用说明.md) for detailed Chinese documentation.

## 🤝 Contributing

1. Fork the repository
2. Create your feature branch
3. Commit your changes
4. Push to the branch
5. Create a Pull Request

## 📄 License

MIT License

## 🙏 Acknowledgments

- [SiliconFlow](https://siliconflow.cn) - LLM API
- [ChromaDB](https://www.trychroma.com/) - Vector Database
- [FastAPI](https://fastapi.tiangolo.com/) - Web Framework
