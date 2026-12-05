# -*- coding: utf-8 -*-
"""P1 骨架冒烟测试：登录/验证码/鉴权/主要页面 200 检查。"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app

client = app.test_client()
errors = []


def check(name, resp, expect=200):
    ok = resp.status_code == expect
    print(("[OK]  " if ok else "[FAIL]") + " %-38s -> %s (期望 %s)" % (name, resp.status_code, expect))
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


# 未登录访问受保护页 -> 跳转登录
check("未登录访问 /dashboard", client.get("/dashboard"), 302)
check("未登录访问 /customers", client.get("/customers"), 302)

check("GET /login", client.get("/login"))
r = login()
check("POST /login 正确凭证", r, 302)

# 登录后各页面（"/" 设计为跳转到 /dashboard，故期望 302）
check("GET / 首页", client.get("/"), 302)
check("GET /dashboard", client.get("/dashboard"))
check("GET /customers", client.get("/customers"))
check("GET /customers 搜索", client.get("/customers?keyword=客户&industry=制造业"))
check("GET /customers/new", client.get("/customers/new"))
check("GET /customers/1 详情", client.get("/customers/1"))
check("GET /customers/1/edit", client.get("/customers/1/edit"))
check("GET /customers/export", client.get("/customers/export"))
check("GET /profile", client.get("/profile"))
check("GET /logout", client.get("/logout"), 302)

# 登出后跳转回登录
check("登出后 /customers", client.get("/customers"), 302)

# 验证码错误场景
client2 = app.test_client()
client2.get("/login")
r2 = client2.post("/login", data={"username": "admin", "password": "admin123", "captcha": "0000"})
check("错误验证码提示", r2)

# 低权限账号登录与基本访问检查
r3 = login("sales", "123456")
check("sales 登录", r3, 302)
check("sales GET /customers", client.get("/customers"))
check("sales GET /customers/new", client.get("/customers/new"))

print()
if errors:
    print("失败项：%s" % ", ".join(errors))
    sys.exit(1)
print("冒烟测试全部通过")
