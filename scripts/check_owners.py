# -*- coding: utf-8 -*-
"""查看种子客户的负责人分布（评估数据级权限改造影响面）。"""
import os
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
conn = sqlite3.connect(os.path.join(BASE, "data", "crm.db"))
print(conn.execute(
    "SELECT c.id, c.name, u.username FROM customers c "
    "LEFT JOIN users u ON c.owner_id = u.id ORDER BY c.id").fetchall())
conn.close()
