"""
向量知识库模块
使用 Chroma + SiliconFlow bge-m3 API 实现语义搜索
"""
import chromadb
from chromadb.config import Settings
import requests
import os
from typing import List, Dict
from dotenv import load_dotenv
from logging_config import setup_logger
logger = setup_logger()

# 加载 .env 配置
load_dotenv()

# 向量数据库路径（基于项目目录的相对路径，换电脑也能用）
_PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
_DEFAULT_CHROMA = os.path.join(_PROJECT_DIR, "数据库", "chroma_db")
CHROMA_PATH = os.getenv("CHROMA_PATH", _DEFAULT_CHROMA)

# SiliconFlow Embedding API 配置
EMBEDDING_API_URL = os.getenv("SILICONFLOW_BASE_URL", "https://api.siliconflow.cn/v1") + "/embeddings"
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3")

# 从统一配置读取阈值（避免各处硬编码不一致）
try:
    from config import VECTOR_DISTANCE_THRESHOLD, VECTOR_TOP_K
except ImportError:
    VECTOR_DISTANCE_THRESHOLD = 0.50
    VECTOR_TOP_K = 2

# 全局变量
_chroma_client = None
_collection = None


def _get_api_key():
    """获取 API Key"""
    return os.getenv("SILICONFLOW_API_KEY", "")


def _call_embedding_api(texts: List[str]) -> List[List[float]]:
    """
    调用 SiliconFlow Embedding API 生成向量
    
    Args:
        texts: 待向量化的文本列表
        
    Returns:
        向量列表
    """
    api_key = _get_api_key()
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    
    # SiliconFlow 支持 batch，但限制每次最多 2048 个文本
    embeddings = []
    batch_size = 20
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i+batch_size]
        body = {
            "model": EMBEDDING_MODEL,
            "input": batch,
            "encoding_format": "float"
        }
        resp = requests.post(EMBEDDING_API_URL, headers=headers, json=body, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        # 按 index 排序确保顺序一致
        sorted_data = sorted(data["data"], key=lambda x: x["index"])
        for item in sorted_data:
            embeddings.append(item["embedding"])
    
    return embeddings


def get_chroma_client():
    """获取 Chroma 客户端（单例模式）"""
    global _chroma_client
    if _chroma_client is None:
        os.makedirs(CHROMA_PATH, exist_ok=True)
        _chroma_client = chromadb.PersistentClient(
            path=CHROMA_PATH,
            settings=Settings(anonymized_telemetry=False)
        )
    return _chroma_client


def get_collection():
    """获取知识库集合"""
    global _collection
    if _collection is None:
        client = get_chroma_client()
        _collection = client.get_or_create_collection(
            name="knowledge_base",
            metadata={"hnsw:space": "cosine"}
        )
    return _collection


def add_document(doc_id: str, content: str, metadata: Dict = None) -> bool:
    """
    添加文档到向量库
    
    Args:
        doc_id: 文档唯一ID
        content: 文档内容
        metadata: 可选的元数据
    """
    try:
        collection = get_collection()
        
        # 通过 API 生成向量嵌入
        embeddings = _call_embedding_api([content])
        
        # 添加到 Chroma
        collection.add(
            ids=[doc_id],
            embeddings=embeddings,
            documents=[content],
            metadatas=[metadata or {}]
        )
        return True
    except Exception as e:
        logger.error(f"添加文档失败: {e}", exc_info=True)
        return False


def search_documents(query: str, top_k: int = 3) -> List[str]:
    """
    语义搜索文档
    
    Args:
        query: 查询文本
        top_k: 返回最相关的几条结果
        
    Returns:
        相关文档内容列表
    """
    try:
        collection = get_collection()
        
        # 通过 API 生成查询向量
        query_embeddings = _call_embedding_api([query])
        
        # 向量搜索
        results = collection.query(
            query_embeddings=query_embeddings,
            n_results=top_k,
            include=["documents", "distances"]
        )
        
        # 提取文档内容
        documents = results["documents"][0] if results["documents"] else []
        distances = results["distances"][0] if results["distances"] else []
        
        # 过滤掉相似度太低的（距离 > VECTOR_DISTANCE_THRESHOLD 认为不相关）
        filtered = []
        for doc, dist in zip(documents, distances):
            if dist < VECTOR_DISTANCE_THRESHOLD:  # cosine距离，越小越相似，阈值统一在 config.py 中维护
                filtered.append(doc)
        
        return filtered
    except Exception as e:
        logger.error(f"搜索失败: {e}", exc_info=True)
        return []


def delete_document(doc_id: str) -> bool:
    """删除文档"""
    try:
        collection = get_collection()
        collection.delete(ids=[doc_id])
        return True
    except Exception as e:
        logger.error(f"删除文档失败: {e}", exc_info=True)
        return False


def get_all_documents() -> Dict[str, str]:
    """获取所有文档"""
    try:
        collection = get_collection()
        results = collection.get()
        
        docs = {}
        for doc_id, document in zip(results["ids"], results["documents"]):
            docs[doc_id] = document
        return docs
    except Exception as e:
        logger.error(f"获取文档失败: {e}", exc_info=True)
        return {}


def clear_all():
    """清空向量库"""
    try:
        collection = get_collection()
        all_ids = collection.get()["ids"]
        if all_ids:
            collection.delete(ids=all_ids)
        return True
    except Exception as e:
        logger.error(f"清空失败: {e}", exc_info=True)
        return False


def rebuild_all_embeddings():
    """用新模型重建所有文档的向量嵌入"""
    try:
        collection = get_collection()
        # 获取所有文档（不含旧向量）
        results = collection.get(include=["documents", "metadatas"])
        
        if not results["ids"]:
            logger.info("知识库为空，无需重建")
            return True
        
        logger.info(f"开始重建 {len(results['ids'])} 条文档的向量嵌入...")
        
        # 获取所有文本
        texts = results["documents"]
        doc_ids = results["ids"]
        metadatas = results["metadatas"]
        
        # 批量生成新向量
        new_embeddings = _call_embedding_api(texts)
        
        # 先删除旧数据
        collection.delete(ids=doc_ids)
        
        # 重新添加（使用新向量）
        collection.add(
            ids=doc_ids,
            embeddings=new_embeddings,
            documents=texts,
            metadatas=metadatas
        )
        
        logger.info(f"成功重建 {len(doc_ids)} 条文档的向量嵌入")
        return True
    except Exception as e:
        logger.error(f"重建嵌入失败: {e}", exc_info=True)
        return False


# 初始化
if __name__ == "__main__":
    logger.info("向量库模块加载完成（SiliconFlow bge-m3 API 模式）")
    logger.info(f"存储路径: {CHROMA_PATH}")
    logger.info(f"嵌入模型: {EMBEDDING_MODEL}（云端 API）")
