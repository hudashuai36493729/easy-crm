# -*- coding: utf-8 -*-
"""清理 admin-dev 自测遗留角色（t_role_*）与测试文件（测试.txt 记录+磁盘文件）。幂等。"""
import os
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "data", "crm.db")
UPLOAD = os.path.join(BASE, "data", "uploads")
conn = sqlite3.connect(DB)
cur = conn.cursor()

# 1. 测试角色：code 形如 t_role_*
rows = cur.execute("SELECT id, code FROM roles WHERE code LIKE 't\\_role\\_%' ESCAPE '\\'").fetchall()
for rid, code in rows:
    cur.execute("DELETE FROM role_permissions WHERE role_id = ?", (rid,))
    cur.execute("DELETE FROM roles WHERE id = ?", (rid,))
    print("删除角色", code)
conn.commit()

# 2. 测试文件：文件名"测试.txt"（自测上传），先删磁盘文件再删记录
rows = cur.execute("SELECT id, filename, stored_name FROM files WHERE filename LIKE '%测试%'").fetchall()
for fid, fname, stored in rows:
    p = os.path.join(UPLOAD, stored)
    if os.path.isfile(p):
        os.remove(p)
        print("删除磁盘文件", stored)
    cur.execute("DELETE FROM files WHERE id = ?", (fid,))
    print("删除文件记录", fname)
conn.commit()

print("--- 清理后 ---")
print("roles:", cur.execute("SELECT id, code FROM roles").fetchall())
print("files:", cur.execute("SELECT id, filename FROM files").fetchall())
print("uploads 目录:", os.listdir(UPLOAD))
conn.close()
print("清理完成")
