# -*- coding: utf-8 -*-
"""一次性迁移：服务状态旧词汇 -> 新词汇（待处理/处理中/已完成）。幂等。"""
import os
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "data", "crm.db")

mapping = {"已创建": "待处理", "已分配": "处理中", "已处理": "已完成", "已反馈": "已完成"}
conn = sqlite3.connect(DB)
for old, new in mapping.items():
    n = conn.execute("UPDATE services SET status=? WHERE status=?", (new, old)).rowcount
    if n:
        print("%s -> %s : %d 条" % (old, new, n))
conn.commit()
print("当前状态分布:", conn.execute(
    "SELECT status, COUNT(*) FROM services GROUP BY status").fetchall())
conn.close()
print("迁移完成")
