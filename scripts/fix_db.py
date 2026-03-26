import sqlite3

conn = sqlite3.connect('data/rag_system.db')

print("迁移前的数据:")
cursor = conn.execute('SELECT id, filename, permission_level FROM documents')
for row in cursor:
    print(f"  ID={row[0]}, filename={row[1]}, permission_level={row[2]}")

print("\n执行迁移...")
conn.execute("UPDATE documents SET permission_level = 'SECRET' WHERE permission_level = 'secret'")
conn.execute("UPDATE documents SET permission_level = 'SECRET' WHERE permission_level = 'PRIVATE'")
conn.execute("UPDATE documents SET permission_level = 'CONFIDENTIAL' WHERE permission_level = 'confidential'")
conn.execute("UPDATE documents SET permission_level = 'CONFIDENTIAL' WHERE permission_level = 'DEPARTMENT'")
conn.execute("UPDATE documents SET permission_level = 'CONFIDENTIAL' WHERE permission_level = 'PROJECT'")
conn.execute("UPDATE documents SET permission_level = 'PUBLIC' WHERE permission_level = 'public'")
conn.execute("UPDATE documents SET permission_level = 'INTERNAL' WHERE permission_level = 'internal'")
conn.commit()

print("\n迁移后的数据:")
cursor = conn.execute('SELECT id, filename, permission_level FROM documents')
for row in cursor:
    print(f"  ID={row[0]}, filename={row[1]}, permission_level={row[2]}")

conn.close()
print("\n迁移完成!")
