# -*- coding: utf-8 -*-
"""清理自测遗留数据，恢复纯净演示库。幂等（按特征匹配）。"""
import os
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "data", "crm.db")
conn = sqlite3.connect(DB)
cur = conn.cursor()


def report(sql, args=()):
    rows = cur.execute(sql, args).fetchall()
    if rows:
        print(sql[:60], "->", rows)
    return rows


# 1. 服务：自测遗留
report("DELETE FROM services WHERE title LIKE '自测%' OR title LIKE '%自测%'")
# 2. 机会：自测遗留
report("DELETE FROM opportunities WHERE name LIKE '自测%' OR name LIKE '%自测%'")
# 3. 订单：自测遗留（remark=自测订单）及其明细
test_orders = [r[0] for r in cur.execute(
    "SELECT id FROM orders WHERE remark LIKE '%自测%' OR remark LIKE '%test%'").fetchall()]
for oid in test_orders:
    cur.execute("DELETE FROM order_items WHERE order_id = ?", (oid,))
cur.execute("DELETE FROM orders WHERE remark LIKE '%自测%' OR remark LIKE '%test%'")
if test_orders:
    print("删除测试订单", test_orders)
# 4. 用户：admin-dev 自测使用 testops 前缀
test_users = [r[0] for r in cur.execute(
    "SELECT id FROM users WHERE username LIKE 'testops%'").fetchall()]
for uid in test_users:
    cur.execute("DELETE FROM operation_logs WHERE user_id = ?", (uid,))
cur.execute("DELETE FROM users WHERE username LIKE 'testops%'")
if test_users:
    print("删除测试用户", test_users)
# 5. 角色：test 前缀（无用户引用后删除）
test_roles = [r[0] for r in cur.execute(
    "SELECT id FROM roles WHERE code LIKE 'test%'").fetchall()]
for rid in test_roles:
    cur.execute("DELETE FROM role_permissions WHERE role_id = ?", (rid,))
cur.execute("DELETE FROM roles WHERE code LIKE 'test%'")
if test_roles:
    print("删除测试角色", test_roles)
# 6. 字典条目：自测前缀
report("DELETE FROM dict_items WHERE label LIKE 'test%' OR label LIKE '%自测%'")
# 7. 文件：自测前缀（磁盘文件留待手工清理，记录先删）
report("DELETE FROM files WHERE filename LIKE 'test%' OR filename LIKE '%自测%'")
conn.commit()
print("--- 清理后数据量 ---")
for t in ("services", "opportunities", "orders", "order_items", "users", "roles",
          "role_permissions", "dict_items", "files", "customers", "contacts",
          "followups", "cares", "transfers", "loss_records", "operation_logs"):
    print(t, cur.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0])
conn.close()
print("清理完成")
