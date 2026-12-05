# -*- coding: utf-8 -*-
"""认证与权限（决策 D6/D7）：
- 密码：PBKDF2-SHA256 随机盐哈希（参考项目为 MD5+盐，此处升级为更安全算法，保留加盐精神）
- 会话：服务端 session（uid）
- 权限：RBAC（用户->角色->权限点），admin 角色拥有全部权限（perms=None 表示全部）
"""
import functools
import hashlib
import secrets

from flask import abort, g, jsonify, redirect, request, session, url_for

from .db import query, query_one

ADMIN_ROLE_CODE = "admin"

PBKDF2_ITERATIONS = 100_000


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ITERATIONS
    )
    return "%s$%s" % (salt, digest.hex())


def verify_password(password, stored):
    try:
        salt, _ = stored.split("$", 1)
    except (ValueError, AttributeError):
        return False
    return secrets.compare_digest(hash_password(password, salt), stored)


def login_user(uid):
    session.permanent = True
    session["uid"] = uid


def logout_user():
    session.clear()


def _perms_for(user):
    """admin 角色返回 None（表示全部权限）；其余返回权限码集合。"""
    if user.get("role_code") == ADMIN_ROLE_CODE:
        return None
    rows = query(
        "SELECT p.code FROM permissions p JOIN role_permissions rp "
        "ON p.id = rp.permission_id WHERE rp.role_id = ?",
        (user["role_id"],),
    )
    return {r["code"] for r in rows}


def _load_user(uid):
    u = query_one(
        "SELECT u.*, r.code AS role_code, r.name AS role_name "
        "FROM users u LEFT JOIN roles r ON u.role_id = r.id WHERE u.id = ?",
        (uid,),
    )
    if not u:
        return None
    u["perms"] = _perms_for(u)
    return u


def current_user():
    """当前登录用户（含 role_code/role_name/perms），未登录返回 None。"""
    if "cached_user" not in g:
        uid = session.get("uid")
        g.cached_user = _load_user(uid) if uid else None
    return g.cached_user


def has_perm(code, user=None):
    user = user or current_user()
    if not user or user.get("status") != 1:
        return False
    perms = user["perms"]
    if perms is None:
        return True
    return code in perms


def _is_ajax():
    return (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or request.path.startswith("/api/")
    )


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        u = current_user()
        if not u:
            if _is_ajax():
                return jsonify({"ok": False, "msg": "未登录"}), 401
            return redirect(url_for("auth.login", next=request.path))
        if u.get("status") != 1:
            logout_user()
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped


def perm_required(code):
    def deco(view):
        @functools.wraps(view)
        def wrapped(*args, **kwargs):
            if not has_perm(code):
                if _is_ajax():
                    return jsonify({"ok": False, "msg": "无操作权限"}), 403
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return deco


def data_scope(user=None):
    """数据级权限（决策 D13）：sales 角色只能看到/操作自己负责客户的数据。
    返回 (where_sql, args)：受限时 where_sql 形如 "c.owner_id = ?"（调用方自行拼 AND），
    不受限（admin/manager）返回 ("", [])。注意：片段里的表别名固定为 c（customers）。"""
    u = user or current_user()
    if u and u["role_code"] == "sales":
        return "c.owner_id = ?", [u["id"]]
    return "", []


def ensure_customer_owner(cid, user=None):
    """校验销售只能操作自己负责的客户：非本人负责则 abort(403)。admin/manager 放行。"""
    u = user or current_user()
    if u and u["role_code"] == "sales":
        row = query_one("SELECT owner_id FROM customers WHERE id = ?", (cid,))
        if not row or row["owner_id"] != u["id"]:
            abort(403)
