# -*- coding: utf-8 -*-
"""演示数据微调：已有处理结果的种子服务标记为已完成。幂等。"""
import os
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "data", "crm.db")
conn = sqlite3.connect(DB)
conn.execute(
    "UPDATE services SET status='已完成' WHERE title='系统使用咨询' "
    "AND handler_result != '' AND status != '已完成'")
conn.commit()
print(conn.execute(
    "SELECT id, title, status FROM services ORDER BY id").fetchall())
conn.close()
print("完成")
