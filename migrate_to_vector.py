"""
迁移脚本：将 SQLite 知识库迁移到向量库
"""
from database import get_all_knowledge
from vector_store import add_document, clear_all


def migrate():
    """执行迁移"""
    print("=" * 50)
    print("开始迁移知识库到向量存储")
    print("=" * 50)
    
    # 1. 获取所有现有知识
    knowledge = get_all_knowledge()
    print(f"[INFO] 从 SQLite 读取到 {len(knowledge)} 条知识")
    
    if not knowledge:
        print("[WARN] 没有数据需要迁移")
        return
    
    # 2. 清空现有向量库（避免重复）
    print("[INFO] 清空现有向量库...")
    clear_all()
    
    # 3. 迁移到向量库
    print("[INFO] 开始迁移...")
    success_count = 0
    fail_count = 0
    
    for key, value in knowledge.items():
        # 使用 key 作为 doc_id，value 作为内容
        success = add_document(
            doc_id=key,
            content=value,
            metadata={"source": "migrated", "original_key": key}
        )
        if success:
            success_count += 1
            print(f"  [OK] {key}")
        else:
            fail_count += 1
            print(f"  [FAIL] {key}")
    
    print("=" * 50)
    print(f"[OK] 迁移完成: 成功 {success_count} 条, 失败 {fail_count} 条")
    print("=" * 50)


if __name__ == "__main__":
    migrate()
