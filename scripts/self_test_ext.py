# -*- coding: utf-8 -*-
"""客户扩展域自测脚本（scripts/self_test_ext.py）
覆盖：admin 登录 -> 全部列表/表单页 GET 200 -> 新增 contact/followup/care/transfer
(带 ?customer_id=1 期望 302 且 Location 为 /customers/1) -> 编辑页 GET/POST ->
删除接口 POST -> 流失 预警->暂缓->确认 全链路 -> sales 用户越权访问期望 403。
不修改种子数据：转移使用客户原负责人；流失链路使用临时客户，测完清理。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app                      # noqa: E402
from crm.db import get_conn              # noqa: E402

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print("%s - %s%s" % ("PASS" if cond else "FAIL", name,
                         (" | " + str(detail)) if detail else ""))


def sql(sql_, args=()):
    """独立连接执行 SQL，返回 dict 列表。"""
    conn = get_conn()
    try:
        rows = [dict(r) for r in conn.execute(sql_, args).fetchall()]
        conn.commit()
        return rows
    finally:
        conn.close()


def login(client, username, password):
    """登录：GET /login + /captcha 读 session 验证码后 POST。"""
    client.get("/login")
    client.get("/captcha")
    with client.session_transaction() as sess:
        captcha = sess.get("captcha", "")
    return client.post("/login",
                       data={"username": username, "password": password,
                             "captcha": captcha},
                       follow_redirects=False)


def get(client, url, code=200):
    r = client.get(url)
    check("GET %s -> %d" % (url, r.status_code), r.status_code == code,
          "got %d" % r.status_code)
    return r


def post(client, url, data, code=302, loc_end=None):
    r = client.post(url, data=data, follow_redirects=False)
    ok = r.status_code == code
    detail = "got %d" % r.status_code
    if ok and loc_end:
        loc = r.headers.get("Location", "")
        ok = loc.endswith(loc_end)
        detail = "Location=%s" % loc
    check("POST %s -> %s%s" % (url, ("302->%s" % loc_end) if loc_end else str(code), ""),
          ok, detail)
    return r


client = app.test_client()

# ---------------------------------------------------------------- 登录
r = login(client, "admin", "admin123")
check("admin 登录 -> 302", r.status_code == 302, "got %d" % r.status_code)

# ---------------------------------------------------------------- 列表/表单页
get(client, "/", code=302)  # 首页按项目约定重定向到默认页
get(client, "/customers/1")  # 客户详情页（含指向 contact_create/followup_create 的按钮，验证 url_for 端点可达）
for path in ["/contacts", "/contacts/new", "/followups", "/followups/new",
             "/cares", "/cares/new", "/transfers", "/transfers/new", "/loss"]:
    get(client, path)

# ---------------------------------------------------------------- 新增（带 customer_id=1）
post(client, "/contacts/new?customer_id=1",
     {"customer_id": "1", "name": "自测联系人", "gender": "男",
      "position": "经理", "phone": "13800000000", "email": "t@t.com",
      "qq": "123", "wechat": "wx1", "is_main": "on", "remark": "自测数据"},
     loc_end="/customers/1")
cid = sql("SELECT id FROM contacts WHERE name='自测联系人' ORDER BY id DESC LIMIT 1")[0]["id"]

post(client, "/followups/new?customer_id=1",
     {"customer_id": "1", "contact_id": str(cid), "method": "电话",
      "content": "自测跟进内容", "next_time": "2026-12-10T10:00"},
     loc_end="/customers/1")
fid = sql("SELECT id FROM followups WHERE content='自测跟进内容' ORDER BY id DESC LIMIT 1")[0]["id"]

post(client, "/cares/new?customer_id=1",
     {"customer_id": "1", "type": "生日关怀", "content": "自测关怀内容",
      "care_date": "2026-12-05"},
     loc_end="/customers/1")
caid = sql("SELECT id FROM cares WHERE content='自测关怀内容' ORDER BY id DESC LIMIT 1")[0]["id"]

owner = sql("SELECT owner_id FROM customers WHERE id=1")[0]["owner_id"]
post(client, "/transfers/new?customer_id=1",
     {"customer_id": "1", "to_user_id": str(owner), "reason": "自测转移"},
     loc_end="/customers/1")
tid = sql("SELECT id FROM transfers WHERE reason='自测转移' ORDER BY id DESC LIMIT 1")[0]["id"]
check("转移后客户1负责人未变", sql("SELECT owner_id FROM customers WHERE id=1")[0]["owner_id"] == owner)

# ---------------------------------------------------------------- 编辑页
get(client, "/contacts/%d/edit" % cid)
get(client, "/followups/%d/edit" % fid)
get(client, "/cares/%d/edit" % caid)
post(client, "/contacts/%d/edit" % cid,
     {"customer_id": "1", "name": "自测联系人改", "gender": "女", "position": "主管",
      "phone": "13900000000", "email": "t2@t.com", "qq": "", "wechat": "",
      "is_main": "", "remark": "自测数据-改"}, loc_end="/contacts")
post(client, "/followups/%d/edit" % fid,
     {"customer_id": "1", "contact_id": "", "method": "拜访",
      "content": "自测跟进内容-改", "next_time": ""}, loc_end="/followups")
post(client, "/cares/%d/edit" % caid,
     {"customer_id": "1", "type": "节日问候", "content": "自测关怀内容-改",
      "care_date": "2026-12-06"}, loc_end="/cares")

# ---------------------------------------------------------------- 列表再查（含新增数据）
get(client, "/contacts?keyword=自测")
get(client, "/followups?keyword=自测")
get(client, "/cares?keyword=自测")
get(client, "/transfers")

# ---------------------------------------------------------------- 流失全链路（临时客户）
now = "2026-12-05 10:00:00"
tmp = sql("INSERT INTO customers (name, owner_id, status, created_at, updated_at) "
          "VALUES ('__自测临时客户__', 1, '正常', ?, ?)", (now, now))
# 注意：get_conn 的 execute 不返回 lastrowid，直接查 id
tcid = sql("SELECT id FROM customers WHERE name='__自测临时客户__'")[0]["id"]
sql("INSERT INTO loss_records (customer_id, type, reason, operator_id, created_at) "
    "VALUES (?, '流失预警', '自测预警', 1, ?)", (tcid, now))
rid = sql("SELECT id FROM loss_records WHERE customer_id=? AND type='流失预警' "
          "ORDER BY id DESC LIMIT 1", (tcid,))[0]["id"]

get(client, "/loss?keyword=__自测临时客户__")

# 预警 -> 暂缓
r = post(client, "/loss/%d/release" % rid, {"reason": "自测暂缓"})
latest = sql("SELECT type FROM loss_records WHERE customer_id=? ORDER BY id DESC LIMIT 1", (tcid,))
status = sql("SELECT status FROM customers WHERE id=?", (tcid,))
check("release 后最新记录=暂缓流失", latest and latest[0]["type"] == "暂缓流失", latest)
check("release 后客户状态=暂缓流失", status and status[0]["status"] == "暂缓流失", status)

# 暂缓 -> 确认
rid2 = sql("SELECT id FROM loss_records WHERE customer_id=? AND type='暂缓流失' "
           "ORDER BY id DESC LIMIT 1", (tcid,))[0]["id"]
post(client, "/loss/%d/confirm" % rid2, {"reason": "自测确认"})
latest = sql("SELECT type FROM loss_records WHERE customer_id=? ORDER BY id DESC LIMIT 1", (tcid,))
status = sql("SELECT status FROM customers WHERE id=?", (tcid,))
check("confirm 后最新记录=确认流失", latest and latest[0]["type"] == "确认流失", latest)
check("confirm 后客户状态=已流失", status and status[0]["status"] == "已流失", status)

# 已流失客户再点 confirm 应失败且状态不变
post(client, "/loss/%d/confirm" % rid2, {"reason": "重复确认"}, code=302)
status = sql("SELECT status FROM customers WHERE id=?", (tcid,))
check("重复 confirm 后状态仍为已流失", status and status[0]["status"] == "已流失", status)

# ---------------------------------------------------------------- 删除接口（admin）
post(client, "/followups/%d/delete" % fid, {}, loc_end="/followups")
post(client, "/cares/%d/delete" % caid, {}, loc_end="/cares")
post(client, "/contacts/%d/delete" % cid, {}, loc_end="/contacts")
check("followup 已删除", not sql("SELECT id FROM followups WHERE id=?", (fid,)))
check("care 已删除", not sql("SELECT id FROM cares WHERE id=?", (caid,)))
check("contact 已删除", not sql("SELECT id FROM contacts WHERE id=?", (cid,)))

# ---------------------------------------------------------------- sales 越权（独立 client）
sc = app.test_client()
r = login(sc, "sales", "123456")
check("sales 登录 -> 302", r.status_code == 302, "got %d" % r.status_code)
get(sc, "/contacts")
get(sc, "/followups")
get(sc, "/cares")
get(sc, "/loss")
get(sc, "/contacts/new")
get(sc, "/followups/new")
get(sc, "/cares/new")
r = sc.post("/contacts/1/delete", data={}, follow_redirects=False)
check("sales POST /contacts/1/delete -> 403", r.status_code == 403, "got %d" % r.status_code)
r = sc.post("/loss/%d/release" % rid, data={}, follow_redirects=False)
check("sales POST /loss/<rid>/release -> 403", r.status_code == 403, "got %d" % r.status_code)
r = sc.get("/transfers")
check("sales GET /transfers -> 403", r.status_code == 403, "got %d" % r.status_code)
r = sc.get("/transfers/new")
check("sales GET /transfers/new -> 403", r.status_code == 403, "got %d" % r.status_code)

# ---------------------------------------------------------------- 清理临时数据
sql("DELETE FROM loss_records WHERE customer_id=?", (tcid,))
sql("DELETE FROM customers WHERE id=?", (tcid,))
sql("DELETE FROM transfers WHERE id=?", (tid,))
check("临时数据已清理",
      not sql("SELECT id FROM customers WHERE name='__自测临时客户__'")
      and not sql("SELECT id FROM transfers WHERE reason='自测转移'"))

# ---------------------------------------------------------------- 汇总
print("\n==== 自测汇总：%d 通过 / %d 失败 ====" % (len(PASS), len(FAIL)))
if FAIL:
    print("失败项：")
    for name in FAIL:
        print("  -", name)
sys.exit(0 if not FAIL else 1)
