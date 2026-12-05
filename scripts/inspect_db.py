# -*- coding: utf-8 -*-
"""查看角色与文件残留，确认演示数据纯净度。"""
import os
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "data", "crm.db")
conn = sqlite3.connect(DB)
cur = conn.cursor()
print("roles:", cur.execute("SELECT id, code, name FROM roles").fetchall())
print("files:", cur.execute("SELECT id, filename, stored_name, size FROM files").fetchall())
print("users:", cur.execute("SELECT id, username, real_name FROM users").fetchall())
print("logs 最近5条:", cur.execute(
    "SELECT module, action, username FROM operation_logs ORDER BY id DESC LIMIT 5").fetchall())
conn.close()
