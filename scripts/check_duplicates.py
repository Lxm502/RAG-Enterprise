import sqlite3

conn = sqlite3.connect('data/rag_system.db')

print("检查数据库中的重复文档:")
cursor = conn.execute('''
    SELECT content_hash, owner_id, COUNT(*) as cnt 
    FROM documents 
    GROUP BY content_hash, owner_id 
    HAVING COUNT(*) > 1
''')
duplicates = cursor.fetchall()
if duplicates:
    print(f"发现 {len(duplicates)} 组重复:")
    for dup in duplicates:
        print(f"  content_hash={dup[0][:20]}..., owner_id={dup[1]}, count={dup[2]}")
else:
    print("没有发现重复文档")

print("\n检查测试2.txt 的 content_hash:")
cursor = conn.execute('''
    SELECT id, filename, content_hash, owner_id 
    FROM documents 
    WHERE filename LIKE '%测试2%'
''')
test_docs = cursor.fetchall()
if test_docs:
    print(f"找到 {len(test_docs)} 个测试2文档:")
    for doc in test_docs:
        print(f"  ID={doc[0]}, filename={doc[1]}, hash={doc[2][:20] if doc[2] else 'None'}..., owner={doc[3]}")
else:
    print("没有找到测试2文档")

conn.close()
