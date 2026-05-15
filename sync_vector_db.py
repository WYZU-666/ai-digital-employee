"""
同步 SQLite 知识库到 ChromaDB 向量库
"""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from database import get_all_knowledge
from vector_store import add_document, delete_document, get_all_documents

# 获取 SQLite 中所有知识
sqlite_kb = get_all_knowledge()
print(f"SQLite 中有 {len(sqlite_kb)} 条知识")

# 获取 ChromaDB 中所有文档
chroma_docs = get_all_documents()
print(f"ChromaDB 中有 {len(chroma_docs)} 条文档")

updated = 0
added = 0

for key, content in sqlite_kb.items():
    if key in chroma_docs:
        # 已存在，先删后加（更新）
        delete_document(key)
        add_document(key, content, {"category": "auto", "source": "init"})
        updated += 1
        print(f"  [更新] {key}")
    else:
        # 新增
        add_document(key, content, {"category": "auto", "source": "init"})
        added += 1
        print(f"  [新增] {key}")

print(f"\n完成！新增 {added} 条，更新 {updated} 条")
