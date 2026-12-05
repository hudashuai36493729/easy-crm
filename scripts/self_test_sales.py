# -*- coding: utf-8 -*-
"""销售域 + 服务域自测（admin + sales 账号）。
覆盖：登录、全部列表/表单/详情页 200、机会/订单(带明细)/服务新增 302、
订单金额重算校验、服务分配、分类页、sales 无权限动作 403。
注意：只做新增与分配，不删除任何种子数据。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app
from crm.db import query, query_one

client = app.test_client()
errors = []


class _FakeResp(object):
    """金额断言包装成假响应，复用 check 打印。"""
    def __init__(self, ok):
        self.status_code = 200 if ok else 500


def check(name, resp, expect=200):
    ok = resp.status_code == expect
    print(("[OK]  " if ok else "[FAIL]") + " %-46s -> %s (期望 %s)"
          % (name, resp.status_code, expect))
    if not ok:
        errors.append(name)


def login(username="admin", password="admin123", c=None):
    if c is None:
        c = client
    c.get("/login")
    c.get("/captcha")  # 模拟页面加载验证码图片，写入 session
    with c.session_transaction() as sess:
        code = sess.get("captcha", "")
    return c.post("/login", data={
        "username": username, "password": password, "captcha": code,
    }, follow_redirects=False)


# ---------------- 1. 登录
check("POST /login admin", login(), 302)

# ---------------- 2. 销售机会
check("GET /opportunities", client.get("/opportunities"))
check("GET /opportunities 搜索", client.get("/opportunities?keyword=华宇&stage=初步接洽&status=1"))
check("GET /opportunities/new", client.get("/opportunities/new"))
check("GET /opportunities/new?customer_id=1", client.get("/opportunities/new?customer_id=1"))
check("GET /opportunities/1/edit", client.get("/opportunities/1/edit"))
r = client.post("/opportunities/new", data={
    "customer_id": "1", "name": "自测-服务器扩容机会", "amount": "88000",
    "stage": "初步接洽", "probability": "50", "expected_date": "2026-12-31",
    "user_id": "1", "status": "1", "description": "自测数据",
}, follow_redirects=False)
check("POST /opportunities/new (customer_id=1)", r, 302)

# ---------------- 3. 订单管理
check("GET /orders", client.get("/orders"))
check("GET /orders 搜索", client.get("/orders?keyword=华宇&status=待审核&start_date=2025-01-01&end_date=2026-12-31"))
check("GET /orders/new", client.get("/orders/new"))
check("GET /orders/new?customer_id=1", client.get("/orders/new?customer_id=1"))
check("GET /orders/1 详情", client.get("/orders/1"))
# 明细行用 list 值模拟 product_id[]/quantity[]（werkzeug MultiDict 支持 getlist）
r = client.post("/orders/new", data={
    "customer_id": "1", "opportunity_id": "",
    "order_date": "2026-12-05", "status": "待审核", "user_id": "1",
    "remark": "自测订单",
    "product_id[]": ["1", "2"], "quantity[]": ["1", "2"],
}, follow_redirects=False)
check("POST /orders/new 带明细", r, 302)
# 验证新订单金额 = 产品1价格*1 + 产品2价格*2，且明细 2 行
with app.app_context():
    latest = query_one("SELECT * FROM orders ORDER BY id DESC LIMIT 1")
    p1 = query_one("SELECT price FROM products WHERE id = 1")["price"]
    p2 = query_one("SELECT price FROM products WHERE id = 2")["price"]
    expect_total = round(p1 * 1 + p2 * 2, 2)
    got_total = round(latest["total_amount"], 2)
    items = query("SELECT * FROM order_items WHERE order_id = ?", (latest["id"],))
check("新订单 total_amount 重算正确 (%.2f)" % expect_total,
      _FakeResp(abs(got_total - expect_total) < 0.01 and len(items) == 2), 200)
check("新订单 order_no 生成", _FakeResp(bool(latest["order_no"])), 200)
check("GET /orders/%s 新订单详情" % latest["id"], client.get("/orders/%s" % latest["id"]))


# ---------------- 4. 产品管理
check("GET /products", client.get("/products"))
check("GET /products 搜索", client.get("/products?keyword=CRM&category_id=1"))
check("GET /products/new", client.get("/products/new"))
check("GET /products/1/edit", client.get("/products/1/edit"))
check("GET /products/categories", client.get("/products/categories"))

# ---------------- 5. 服务管理
check("GET /services", client.get("/services"))
check("GET /services 搜索", client.get("/services?keyword=咨询&type=咨询&status=处理中"))
check("GET /services/new", client.get("/services/new"))
check("GET /services/new?customer_id=1", client.get("/services/new?customer_id=1"))
check("GET /services/1 详情", client.get("/services/1"))
r = client.post("/services/new", data={
    "customer_id": "1", "title": "自测-售后巡检", "type": "咨询",
    "content": "自测服务内容",
}, follow_redirects=False)
check("POST /services/new (customer_id=1)", r, 302)
r = client.post("/services/1/assign", data={"assignee_id": "1"},
                follow_redirects=False)
check("POST /services/1/assign", r, 302)
with app.app_context():
    s1 = query_one("SELECT status, assignee_id FROM services WHERE id = 1")
check("服务1分配后状态=处理中",
      _FakeResp(s1["status"] == "处理中" and s1["assignee_id"] == 1), 200)

# ---------------- 6. sales 低权限账号：无权限动作 403
client2 = app.test_client()
r = login("sales", "123456", c=client2)
check("POST /login sales", r, 302)
check("sales GET /opportunities", client2.get("/opportunities"))
# sales 无 opportunity:delete -> 403（该动作不执行，不删种子数据）
check("sales POST /opportunities/1/delete -> 403",
      client2.post("/opportunities/1/delete"), 403)

print()
if errors:
    print("失败项：%s" % ", ".join(errors))
    sys.exit(1)
print("销售域/服务域自测全部通过")
