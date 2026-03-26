import sqlite3

conn = sqlite3.connect('data/rag_system.db')
cursor = conn.execute('SELECT id, filename, content_hash, owner_id FROM documents ORDER BY id')
rows = cursor.fetchall()
print('Total documents:', len(rows))
for r in rows:
    hash_preview = r[2][:20] if r[2] else 'None'
    print(f'ID={r[0]}, filename={r[1]}, hash={hash_preview}..., owner={r[3]}')
conn.close()
