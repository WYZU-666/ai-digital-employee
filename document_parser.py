"""
文档自动解析模块 - 支持 PDF/Word/TXT 自动提取内容
"""

import os
import re
from pathlib import Path

# 尝试导入文档解析库
try:
    import PyPDF2
    PDF_SUPPORT = True
except ImportError:
    PDF_SUPPORT = False

try:
    from docx import Document
    DOCX_SUPPORT = True
except ImportError:
    DOCX_SUPPORT = False


def parse_pdf(file_path: str) -> str:
    """解析 PDF 文件"""
    if not PDF_SUPPORT:
        return "错误：未安装 PyPDF2，请运行 'pip install PyPDF2'"
    
    try:
        text = ""
        with open(file_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            for page in pdf_reader.pages:
                text += page.extract_text() + "\n"
        return text.strip()
    except Exception as e:
        return f"PDF 解析错误：{str(e)}"


def parse_docx(file_path: str) -> str:
    """解析 Word 文件"""
    if not DOCX_SUPPORT:
        return "错误：未安装 python-docx，请运行 'pip install python-docx'"
    
    try:
        doc = Document(file_path)
        text = "\n".join([paragraph.text for paragraph in doc.paragraphs])
        return text.strip()
    except Exception as e:
        return f"Word 解析错误：{str(e)}"


def parse_txt(file_path: str) -> str:
    """解析 TXT 文件"""
    try:
        with open(file_path, 'r', encoding='utf-8') as file:
            return file.read().strip()
    except UnicodeDecodeError:
        # 尝试其他编码
        with open(file_path, 'r', encoding='gbk') as file:
            return file.read().strip()
    except Exception as e:
        return f"TXT 解析错误：{str(e)}"


def parse_document(file_path: str) -> dict:
    """
    自动识别文件类型并解析内容
    返回：{"success": bool, "content": str, "error": str}
    """
    file_path = Path(file_path)
    
    if not file_path.exists():
        return {"success": False, "content": "", "error": "文件不存在"}
    
    suffix = file_path.suffix.lower()
    
    if suffix == '.pdf':
        content = parse_pdf(str(file_path))
    elif suffix in ['.docx', '.doc']:
        content = parse_docx(str(file_path))
    elif suffix in ['.txt', '.md']:
        content = parse_txt(str(file_path))
    else:
        return {"success": False, "content": "", "error": f"不支持的文件格式：{suffix}"}
    
    # 检查是否返回了错误信息
    if content.startswith("错误：") or content.startswith("PDF 解析错误") or \
       content.startswith("Word 解析错误") or content.startswith("TXT 解析错误"):
        return {"success": False, "content": "", "error": content}
    
    # 清理文本内容
    content = clean_text(content)
    
    return {"success": True, "content": content, "error": ""}


def clean_text(text: str) -> str:
    """清理提取的文本内容"""
    # 移除多余空白
    text = re.sub(r'\s+', ' ', text)
    # 移除特殊控制字符
    text = re.sub(r'[\x00-\x08\x0b-\x0c\x0e-\x1f]', '', text)
    # 规范化换行
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    # 移除多余空行
    text = re.sub(r'\n\s*\n+', '\n\n', text)
    return text.strip()


def split_into_chunks(text: str, chunk_size: int = 500, overlap: int = 50) -> list:
    """
    将长文本分割成小块，便于向量存储
    chunk_size: 每块最大字符数
    overlap: 块之间重叠字符数（保持上下文连贯）
    """
    chunks = []
    start = 0
    
    while start < len(text):
        end = start + chunk_size
        
        # 如果不是最后一块，尝试在句子边界截断
        if end < len(text):
            # 寻找最近的句号、问号、感叹号或换行
            for i in range(end, max(end - 100, start), -1):
                if text[i] in '。！？\n':
                    end = i + 1
                    break
        
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        
        # 下一块的起始位置（考虑重叠）
        start = end - overlap
    
    return chunks


def get_document_info(file_path: str) -> dict:
    """获取文档基本信息"""
    file_path = Path(file_path)
    
    if not file_path.exists():
        return {"error": "文件不存在"}
    
    stat = file_path.stat()
    
    return {
        "filename": file_path.name,
        "size": stat.st_size,
        "size_human": f"{stat.st_size / 1024:.1f} KB" if stat.st_size < 1024*1024 else f"{stat.st_size / (1024*1024):.1f} MB",
        "suffix": file_path.suffix.lower(),
        "modified": stat.st_mtime
    }


# 支持的文件类型
SUPPORTED_TYPES = {
    '.pdf': 'PDF 文档',
    '.docx': 'Word 文档',
    '.doc': 'Word 文档（旧版）',
    '.txt': '纯文本',
    '.md': 'Markdown 文档'
}


def is_supported(file_path: str) -> bool:
    """检查文件类型是否支持"""
    return Path(file_path).suffix.lower() in SUPPORTED_TYPES
