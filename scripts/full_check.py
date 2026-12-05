# -*- coding: utf-8 -*-
"""全链路权限矩阵检查（P5 收尾）：
1) 匿名访问所有主页面 → 302 跳登录
2) admin：全部页面 200（含编辑/详情页）
3) manager：业务+只读系统管理 200，系统管理编辑类 403
4) sales：业务页 200；系统管理/转移/产品 403
5) D13 数据隔离：sales 访问他人负责客户的数据 → 403，表单下拉收敛，越权 POST 被 403 且不落库
说明：contacts/followups/cares/opportunities 只有 列表/new/edit/delete 路由（无详情页），
orders/services 有详情页。检查结束自动清理临时数据（名称含 全检临时 的行）。
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crm import create_app
from crm.db import get_conn

app = create_app()
app.config["TESTING"] = True

PASS = []
FAIL = []


def check(name, cond, note=""):
    if cond:
        PASS.append(name)
    else:
        FAIL.append((name, note))
        print("FAIL - %s | %s" % (name, note))


def q1(sql, args=()):
    conn = get_conn()
    try:
        row = conn.execute(sql, args).fetchone()
        return row[0] if row else None
    finally:
        conn.close()


def login(username, password):
    c = app.test_client()
    c.get("/login")
    c.get("/captcha")
    with c.session_transaction() as s:
        cap = s.get("captcha", "xxxx")
    r = c.post("/login", data={"username": username, "password": password,
                               "captcha": cap, "next": "/dashboard"})
    assert r.status_code == 302, "login failed for %s" % username
    return c


def own_id(table, join, owner):
    """返回某负责人(2=manager/3=sales)拥有的第一条记录 id（None=无此类记录）。"""
    return q1("SELECT %s FROM %s %s WHERE c.owner_id = ? LIMIT 1" % (table + ".id",
              table, join), (owner,))


# ---------------- 运行时数据 ----------------
cid_mgr = q1("SELECT id FROM customers WHERE owner_id = 2 ORDER BY id LIMIT 1")
cid_sales = q1("SELECT id FROM customers WHERE owner_id = 3 ORDER BY id LIMIT 1")
cid_sales2 = q1("SELECT id FROM customers WHERE owner_id = 4 ORDER BY id LIMIT 1")
cname_mgr = q1("SELECT name FROM customers WHERE id = ?", (cid_mgr,))
cname_sales = q1("SELECT name FROM customers WHERE id = ?", (cid_sales,))
contact_mgr = own_id("contacts", "JOIN customers c ON contacts.customer_id = c.id", 2)
contact_sales = own_id("contacts", "JOIN customers c ON contacts.customer_id = c.id", 3)
fu_mgr = q1("SELECT f.id FROM followups f JOIN contacts ct ON f.contact_id = ct.id "
            "JOIN customers c ON ct.customer_id = c.id WHERE c.owner_id = ? LIMIT 1", (2,))
fu_sales = q1("SELECT f.id FROM followups f JOIN contacts ct ON f.contact_id = ct.id "
              "JOIN customers c ON ct.customer_id = c.id WHERE c.owner_id = ? LIMIT 1", (3,))
care_mgr = own_id("cares", "JOIN customers c ON cares.customer_id = c.id", 2)
care_sales = own_id("cares", "JOIN customers c ON cares.customer_id = c.id", 3)
opp_mgr = own_id("opportunities", "JOIN customers c ON opportunities.customer_id = c.id", 2)
opp_sales = own_id("opportunities", "JOIN customers c ON opportunities.customer_id = c.id", 3)
order_mgr = own_id("orders", "JOIN customers c ON orders.customer_id = c.id", 2)
order_sales = own_id("orders", "JOIN customers c ON orders.customer_id = c.id", 3)
svc_mgr = own_id("services", "JOIN customers c ON services.customer_id = c.id", 2)
svc_sales = own_id("services", "JOIN customers c ON services.customer_id = c.id", 3)
today = q1("SELECT DATE('now', 'localtime')")

# ---------------- 1) 匿名 ----------------
anon = app.test_client()
for p in ["/", "/dashboard", "/customers", "/customers/new", "/contacts", "/followups",
          "/cares", "/loss", "/transfers", "/opportunities", "/orders", "/products",
          "/services", "/reports", "/users", "/roles", "/dict", "/logs", "/files",
          "/profile", "/customers/1"]:
    r = anon.get(p)
    check("anon GET %s" % p, r.status_code == 302, "got %s" % r.status_code)

# ---------------- 2) admin ----------------
ac = login("admin", "admin123")
pages200 = ["/dashboard", "/customers", "/customers/new", "/customers/%d" % cid_mgr,
            "/customers/%d/edit" % cid_mgr, "/contacts", "/contacts/new",
            "/followups", "/followups/new", "/cares", "/cares/new", "/loss",
            "/transfers", "/transfers/new", "/opportunities", "/opportunities/new",
            "/orders", "/orders/new", "/products", "/products/new", "/services",
            "/services/new", "/reports", "/users", "/users/new", "/users/2/edit",
            "/roles", "/roles/new", "/roles/2/edit", "/dict", "/dict/type/new",
            "/dict/1/items", "/dict/items/new?tid=1", "/logs", "/files", "/profile"]
for p in pages200:
    r = ac.get(p)
    check("admin GET %s" % p, r.status_code == 200, "got %s" % r.status_code)
for pid, base in [(contact_mgr, "/contacts/"), (fu_mgr, "/followups/"),
                  (care_mgr, "/cares/"), (opp_mgr, "/opportunities/")]:
    if pid is not None:
        r = ac.get(base + str(pid) + "/edit")
        check("admin GET %s%d/edit" % (base, pid), r.status_code == 200, "got %s" % r.status_code)
for pid, base in [(order_mgr, "/orders/"), (svc_mgr, "/services/")]:
    if pid is not None:
        r = ac.get(base + str(pid))
        check("admin GET %s%d" % (base, pid), r.status_code == 200, "got %s" % r.status_code)
html = ac.get("/customers").get_data(as_text=True)
check("admin sees all owners", "张伟" in html and "李娜" in html and "王强" in html)
ac.get("/logout")

# ---------------- 3) manager ----------------
mc = login("manager", "123456")
for p in ["/dashboard", "/customers", "/customers/new", "/users", "/roles", "/dict",
          "/logs", "/files", "/customers/%d" % cid_mgr]:
    r = mc.get(p)
    check("manager GET %s" % p, r.status_code == 200, "got %s" % r.status_code)
for p in ["/users/new", "/users/2/edit", "/roles/new", "/roles/2/edit",
          "/dict/type/new", "/dict/type/1/edit"]:
    r = mc.get(p)
    check("manager GET %s (deny)" % p, r.status_code == 403, "got %s" % r.status_code)
html = mc.get("/customers").get_data(as_text=True)
check("manager sees all owners", "张伟" in html and "李娜" in html)
mc.get("/logout")

# ---------------- 4) sales ----------------
sc = login("sales", "123456")
for p in ["/dashboard", "/customers", "/customers/new", "/contacts", "/followups",
          "/cares", "/loss", "/opportunities", "/opportunities/new", "/orders",
          "/orders/new", "/services", "/services/new", "/reports", "/files", "/profile"]:
    r = sc.get(p)
    check("sales GET %s" % p, r.status_code == 200, "got %s" % r.status_code)
for p in ["/users", "/roles", "/dict", "/logs", "/transfers", "/transfers/new",
          "/products", "/products/new"]:
    r = sc.get(p)
    check("sales GET %s (deny)" % p, r.status_code == 403, "got %s" % r.status_code)

# D13 客户详情/编辑 越权
for cid, expect in [(cid_mgr, 403), (cid_sales, 200), (cid_sales2, 403)]:
    r = sc.get("/customers/%d" % cid)
    check("sales detail cust%d" % cid, r.status_code == expect, "got %s" % r.status_code)
for cid, expect in [(cid_mgr, 403), (cid_sales, 200)]:
    r = sc.get("/customers/%d/edit" % cid)
    check("sales edit cust%d" % cid, r.status_code == expect, "got %s" % r.status_code)

# D13 编辑页越权（有 edit 路由的模块）
for pid, base in [(contact_mgr, "/contacts/"), (contact_sales, "/contacts/"),
                  (fu_mgr, "/followups/"), (fu_sales, "/followups/"),
                  (care_mgr, "/cares/"), (care_sales, "/cares/"),
                  (opp_mgr, "/opportunities/"), (opp_sales, "/opportunities/")]:
    if pid is None:
        print("SKIP - %s edit record not found" % base)
        continue
    expect = 403 if pid in (contact_mgr, fu_mgr, care_mgr, opp_mgr) else 200
    r = sc.get(base + str(pid) + "/edit")
    check("sales GET %s%d/edit" % (base, pid), r.status_code == expect, "got %s" % r.status_code)

# D13 详情页越权（orders/services 有详情路由）
for pid, base in [(order_mgr, "/orders/"), (order_sales, "/orders/"),
                  (svc_mgr, "/services/"), (svc_sales, "/services/")]:
    if pid is None:
        print("SKIP - %s record not found" % base)
        continue
    expect = 403 if pid in (order_mgr, svc_mgr) else 200
    r = sc.get(base + str(pid))
    check("sales GET %s%d" % (base, pid), r.status_code == expect, "got %s" % r.status_code)

# D13 列表数据隔离
html = sc.get("/customers").get_data(as_text=True)
check("sales list hides others", "张伟" not in html and "王强" not in html and "李娜" in html)

# D13 表单下拉收敛
html = sc.get("/customers/new").get_data(as_text=True)
check("sales owners dropdown", "张伟" not in html and "李娜" in html)
for p in ["/contacts/new?customer_id=%d" % cid_sales, "/opportunities/new",
          "/orders/new", "/services/new"]:
    r = sc.get(p)
    html = r.get_data(as_text=True)
    check("sales form %s scoped" % p, r.status_code == 200 and cname_mgr not in html,
          "status %s" % r.status_code)
html = sc.get("/opportunities/new").get_data(as_text=True)
check("sales opp form has own cust", cname_sales in html)

# D13 越权 POST → 403 且不落库
r = sc.post("/contacts/new", data={"customer_id": cid_mgr, "name": "全检临时联系人X",
                                   "gender": "男", "phone": "13800000001"})
check("sales POST contact other cust", r.status_code == 403, "got %s" % r.status_code)
r = sc.post("/contacts/new", data={"customer_id": cid_sales, "name": "全检临时联系人",
                                   "gender": "男", "phone": "13800000002"})
check("sales POST contact own cust", r.status_code == 302, "got %s" % r.status_code)
r = sc.post("/followups/new", data={"customer_id": cid_mgr, "content": "全检临时跟进X",
                                    "method": "电话"})
check("sales POST followup other cust", r.status_code == 403, "got %s" % r.status_code)
r = sc.post("/cares/new", data={"customer_id": cid_mgr, "care_date": today,
                                "content": "全检临时关怀X", "type": "电话问候"})
check("sales POST care other cust", r.status_code == 403, "got %s" % r.status_code)
r = sc.post("/cares/new", data={"customer_id": cid_sales, "care_date": today,
                                "content": "全检临时关怀", "type": "电话问候"})
check("sales POST care own cust", r.status_code == 302, "got %s" % r.status_code)
r = sc.post("/opportunities/new", data={"customer_id": cid_mgr, "name": "全检临时机会X",
                                        "amount": "1000", "probability": "50"})
check("sales POST opp other cust", r.status_code == 403, "got %s" % r.status_code)
r = sc.post("/opportunities/new", data={"customer_id": cid_sales, "name": "全检临时机会",
                                        "amount": "1000", "probability": "50"})
check("sales POST opp own cust", r.status_code == 302, "got %s" % r.status_code)
r = sc.post("/orders/new", data={"customer_id": cid_mgr, "order_date": today,
                                 "product_id[]": "1", "quantity[]": "1"})
check("sales POST order other cust", r.status_code == 403, "got %s" % r.status_code)
r = sc.post("/services/new", data={"customer_id": cid_mgr, "title": "全检临时服务X",
                                   "content": "测试内容", "type": "咨询"})
check("sales POST service other cust", r.status_code == 403, "got %s" % r.status_code)
r = sc.post("/services/new", data={"customer_id": cid_sales, "title": "全检临时服务",
                                   "content": "测试内容", "type": "咨询"})
check("sales POST service own cust", r.status_code == 302, "got %s" % r.status_code)
r = sc.post("/customers/%d/edit" % cid_mgr, data={"name": "全检临时改X"})
check("sales POST customer edit other", r.status_code == 403, "got %s" % r.status_code)
sc.get("/logout")

# 校验越权 POST 未落库
bad = q1("SELECT COUNT(*) FROM ("
         "SELECT name FROM contacts WHERE name LIKE '全检临时%X' UNION ALL "
         "SELECT content FROM followups WHERE content LIKE '全检临时%X' UNION ALL "
         "SELECT content FROM cares WHERE content LIKE '全检临时%X' UNION ALL "
         "SELECT name FROM opportunities WHERE name LIKE '全检临时%X' UNION ALL "
         "SELECT title FROM services WHERE title LIKE '全检临时%X' UNION ALL "
         "SELECT name FROM customers WHERE name LIKE '全检临时%X')")
check("no cross-owner rows written", bad == 0, "found %d" % bad)

# ---------------- 清理临时数据 ----------------
conn = get_conn()
try:
    conn.execute("DELETE FROM contacts WHERE name = '全检临时联系人'")
    conn.execute("DELETE FROM followups WHERE content LIKE '全检临时%'")
    conn.execute("DELETE FROM cares WHERE content LIKE '全检临时%'")
    conn.execute("DELETE FROM opportunities WHERE name LIKE '全检临时%'")
    conn.execute("DELETE FROM services WHERE title LIKE '全检临时%'")
    conn.commit()
finally:
    conn.close()

print("=" * 60)
print("TOTAL: %d passed / %d failed" % (len(PASS), len(FAIL)))
sys.exit(1 if FAIL else 0)
