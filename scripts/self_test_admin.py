# -*- coding: utf-8 -*-
"""系统域自测：统计报表 + 用户/角色/字典/日志/文件。
覆盖任务要求的全部用例，不删除任何种子数据；测试创建的用户/角色/字典条目可保留。
运行：python scripts/self_test_admin.py（在项目根目录执行）"""
import io
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app
from crm.db import query_one

PASS, FAIL = [], []


def check(name, resp, expect):
    """校验 HTTP 响应码。"""
    ok = resp.status_code == expect
    (PASS if ok else FAIL).append(
        "%s [%s] 实际 %d / 期望 %d" % (name, "PASS" if ok else "FAIL", resp.status_code, expect))
    return ok


def check_cond(name, cond):
    """校验布尔条件（如数据库落库断言）。"""
    (PASS if cond else FAIL).append("%s [%s]" % (name, "PASS" if cond else "FAIL"))
    return cond


def db_one(sql, args=()):
    """在应用上下文中执行单行查询（crm.db 依赖 Flask g）。"""
    with app.app_context():
        return query_one(sql, args)


def login(c, username, password):
    """登录：先退出当前会话（auth.login 在已登录时会直接重定向而不切换账号），
    再 GET /login + GET /captcha 读 session['captcha']，最后 POST /login。"""
    c.get("/logout")
    c.get("/login")
    c.get("/captcha")
    with c.session_transaction() as s:
        cap = s.get("captcha", "")
    return c.post("/login",
                  data={"username": username, "password": password, "captcha": cap},
                  follow_redirects=False)


def main():
    ts = str(int(time.time()))[-6:]
    test_user = "testops%s" % ts
    test_role = "t_role_%s" % ts
    test_label = "自测条目%s" % ts
    c = app.test_client()

    # 1. 管理员登录
    check("admin 登录", login(c, "admin", "admin123"), 302)

    # 2. GET 全部页面期望 200
    for path, name in [
        ("/reports", "GET /reports 报表中心"),
        ("/users", "GET /users 用户列表"),
        ("/users/new", "GET /users/new 新增用户页"),
        ("/roles", "GET /roles 角色列表"),
        ("/dict", "GET /dict 字典类型列表"),
        ("/dict/1/items", "GET /dict/1/items 字典条目列表"),
        ("/logs", "GET /logs 操作日志"),
        ("/files", "GET /files 文件管理"),
    ]:
        check(name, c.get(path), 200)

    # 3. 新增用户 → 302；新用户可登录；销售角色访问 /users 被 403
    r = c.post("/users/new", data={
        "username": test_user, "password": "test123456", "real_name": "自测用户",
        "phone": "13800000000", "email": "test@example.com",
        "role_id": "3", "status": "1",
    }, follow_redirects=False)
    check("POST /users/new 新增用户", r, 302)
    check("新用户登录验证", login(c, test_user, "test123456"), 302)
    check("新用户可访问 /dashboard", c.get("/dashboard"), 200)
    check("新用户(销售角色)访问 /users 被 403", c.get("/users"), 403)

    # 切回管理员
    check("admin 重新登录", login(c, "admin", "admin123"), 302)

    # 4. 新增角色 → 302；权限矩阵保存 → 302 且落库
    r = c.post("/roles/new", data={
        "name": "自测角色%s" % ts, "code": test_role, "description": "自测",
        "perm_codes": ["report:view"],
    }, follow_redirects=False)
    check("POST /roles/new 新增角色", r, 302)
    role = db_one("SELECT * FROM roles WHERE code = ?", (test_role,))
    if role:
        r = c.post("/roles/%d/edit" % role["id"], data={
            "name": "自测角色%s" % ts, "code": test_role, "description": "自测-已改",
            "perm_codes": ["report:view", "dict:view"],
        }, follow_redirects=False)
        check("POST /roles/<id>/edit 保存权限矩阵", r, 302)
        n = db_one("SELECT COUNT(*) n FROM role_permissions WHERE role_id = ?",
                   (role["id"],))["n"]
        check_cond("权限矩阵落库（期望 2 条）", n == 2)
    else:
        check_cond("查找到新角色记录", False)

    # 5. 新增字典条目 → 302 且落库
    r = c.post("/dict/items/new?tid=1", data={
        "type_id": "1", "label": test_label, "sort": "999", "enabled": "1",
    }, follow_redirects=False)
    check("POST /dict/items/new 新增字典条目", r, 302)
    it = db_one("SELECT * FROM dict_items WHERE type_id = 1 AND label = ?", (test_label,))
    check_cond("字典条目已落库", it is not None)

    # 6. 文件上传（multipart 字段名 file）→ 302；下载 → 200 且次数 +1
    r = c.post("/files/upload",
               data={"file": (io.BytesIO(b"hello crm"), "测试.txt")},
               content_type="multipart/form-data", follow_redirects=False)
    check("POST /files/upload 上传文件", r, 302)
    f = db_one("SELECT * FROM files WHERE filename = '测试.txt' ORDER BY id DESC LIMIT 1")
    if f:
        check("GET /files/<id>/download 下载文件", c.get("/files/%d/download" % f["id"]), 200)
        n = db_one("SELECT download_count FROM files WHERE id = ?", (f["id"],))
        check_cond("下载次数已 +1", n is not None and n["download_count"] >= 1)
    else:
        check_cond("查找到上传文件记录", False)

    # 7. sales 用户访问 /users → 403
    login(c, "sales", "123456")
    check("sales 访问 /users 被 403", c.get("/users"), 403)

    # 8. 边界用例：admin 角色权限只读、内置账号禁删、筛选页/子表单页
    login(c, "admin", "admin123")
    check("GET /roles/1/edit admin角色只读查看", c.get("/roles/1/edit"), 200)
    n0 = db_one("SELECT COUNT(*) n FROM role_permissions WHERE role_id = 1", ())["n"]
    r = c.post("/roles/1/edit", data={"name": "管理员", "code": "admin",
                                      "perm_codes": ["report:view"]}, follow_redirects=False)
    check("POST /roles/1/edit 修改admin被拒(302)", r, 302)
    n1 = db_one("SELECT COUNT(*) n FROM role_permissions WHERE role_id = 1", ())["n"]
    check_cond("admin 角色权限未被篡改", n0 == n1)
    r = c.post("/users/1/delete", follow_redirects=False)
    check("POST /users/1/delete 内置账号删除被拒(302)", r, 302)
    check_cond("内置管理员仍在", db_one("SELECT id FROM users WHERE id = 1", ()) is not None)
    check("GET /users/1/edit 编辑内置管理员", c.get("/users/1/edit"), 200)
    check("GET /dict/items/new?tid=1 新增条目页", c.get("/dict/items/new?tid=1"), 200)
    check("GET /logs?module=用户管理 筛选日志", c.get("/logs?module=用户管理"), 200)
    r = c.post("/files/upload",
               data={"file": (io.BytesIO(b"evil"), "shell.exe")},
               content_type="multipart/form-data", follow_redirects=False)
    check("POST /files/upload 非法扩展名被拒(302)", r, 302)
    check_cond("非法文件未入库", db_one(
        "SELECT id FROM files WHERE filename = 'shell.exe'", ()) is None)

    # 汇总
    print("=" * 64)
    for line in PASS:
        print("  [PASS]", line)
    for line in FAIL:
        print("  [FAIL]", line)
    print("-" * 64)
    print("共 %d 项：通过 %d，失败 %d" % (len(PASS) + len(FAIL), len(PASS), len(FAIL)))
    sys.exit(0 if not FAIL else 1)


if __name__ == "__main__":
    main()
