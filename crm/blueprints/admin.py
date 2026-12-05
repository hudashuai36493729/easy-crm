# -*- coding: utf-8 -*-
"""系统域：用户管理 / 角色权限 / 数据字典 / 操作日志 / 文件管理。
约定同 customers.py 黄金样板：装饰器顺序 login_required -> perm_required；
写操作 = log_action + flash + redirect；列表 = 筛选 + 分页。

权限说明：seed.py 的角色权限码只有 role:view / role:edit 两个，
因此"新增/删除角色"同样以 role:edit 鉴权（无 role:create/role:delete 码）。
清空日志额外要求 role_code == 'admin'（has_perm 之外再判一次）。"""
import os
import uuid

from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   send_file, url_for)

from .. import auth as authlib
from .. import config
from ..db import execute, insert, query, query_one
from ..utils import get_page_args, log_action, now_str, paginate

bp = Blueprint("admin", __name__)


# ================================================================ 通用辅助
def _int(v, default=0):
    """安全转 int，失败返回默认值（用于下拉/数字表单字段）。"""
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _user_or_404(uid):
    u = query_one("SELECT * FROM users WHERE id = ?", (uid,))
    if not u:
        abort(404)
    return u


def _role_or_404(rid):
    r = query_one("SELECT * FROM roles WHERE id = ?", (rid,))
    if not r:
        abort(404)
    return r


def _dict_type_or_404(tid):
    t = query_one("SELECT * FROM dict_types WHERE id = ?", (tid,))
    if not t:
        abort(404)
    return t


def _file_or_404(fid):
    f = query_one("SELECT * FROM files WHERE id = ?", (fid,))
    if not f:
        abort(404)
    return f


def _human_size(n):
    """字节数转人类可读（B/KB/MB）。"""
    n = _int(n)
    if n >= 1024 * 1024:
        return "%.1f MB" % (n / 1024 / 1024)
    if n >= 1024:
        return "%.1f KB" % (n / 1024)
    return "%d B" % n


def _ensure_download_count():
    """兼容迁移：schema.sql 的 files 表没有 download_count 列（任务要求下载次数统计），
    运行时检测并补列，不动任何源文件，新旧库均可自愈。"""
    try:
        cols = [r["name"] for r in query("PRAGMA table_info(files)")]
        if "download_count" not in cols:
            execute("ALTER TABLE files ADD COLUMN download_count INTEGER NOT NULL DEFAULT 0")
    except Exception:
        pass


def _user_form_vals(u=None, form=None):
    """新增/编辑用户共用的表单值；POST 校验失败时用 form 回填。"""
    v = {"username": "", "real_name": "", "phone": "", "email": "",
         "role_id": "", "status": 1}
    if form is not None:
        v.update({
            "username": form.get("username", "").strip(),
            "real_name": form.get("real_name", "").strip(),
            "phone": form.get("phone", "").strip(),
            "email": form.get("email", "").strip(),
            "role_id": _int(form.get("role_id")),
            "status": _int(form.get("status"), 1),
        })
    elif u is not None:
        for k in v:
            v[k] = u[k] if u[k] is not None else ""
    return v


# ================================================================ 用户管理
@bp.route("/users")
@authlib.login_required
@authlib.perm_required("user:view")
def users():
    """用户列表：用户名/姓名/电话关键词 + 角色 + 状态筛选，分页。"""
    kw = request.args.get("keyword", "").strip()
    role = request.args.get("role_id", "").strip()
    status = request.args.get("status", "").strip()
    where, args = [], []
    if kw:
        where.append("(u.username LIKE ? OR u.real_name LIKE ? OR u.phone LIKE ?)")
        args += ["%%%s%%" % kw] * 3
    if role:
        where.append("u.role_id = ?")
        args.append(_int(role))
    if status:
        where.append("u.status = ?")
        args.append(_int(status))
    wsql = (" WHERE " + " AND ".join(where)) if where else ""
    total = query_one("SELECT COUNT(*) n FROM users u" + wsql, args)["n"]
    pg = paginate(total, get_page_args())
    rows = query(
        "SELECT u.*, r.name AS role_name, r.code AS role_code FROM users u "
        "LEFT JOIN roles r ON u.role_id = r.id" + wsql +
        " ORDER BY u.id LIMIT ? OFFSET ?",
        args + [pg["per_page"], pg["offset"]])
    roles = query("SELECT * FROM roles ORDER BY id")
    return render_template("admin/users_list.html", users=rows, pg=pg,
                           roles=roles, f=request.args.to_dict())


@bp.route("/users/new", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("user:create")
def user_new():
    """新增用户：username + password（≥6 位）+ real_name/phone/email + role_id + status。"""
    roles = query("SELECT * FROM roles ORDER BY id")
    if request.method == "POST":
        v = request.form
        username = v.get("username", "").strip()
        password = v.get("password", "")
        role_id = _int(v.get("role_id"))
        ok = True
        if not username:
            flash("用户名不能为空", "danger")
            ok = False
        if len(password) < 6:
            flash("密码长度不能少于 6 位", "danger")
            ok = False
        if username and query_one("SELECT id FROM users WHERE username = ?", (username,)):
            flash("用户名已存在", "danger")
            ok = False
        if not query_one("SELECT id FROM roles WHERE id = ?", (role_id,)):
            flash("请选择有效角色", "danger")
            ok = False
        if ok:
            insert(
                "INSERT INTO users (username, password_hash, real_name, phone, email, "
                "role_id, status, created_at) VALUES (?,?,?,?,?,?,?,?)",
                (username, authlib.hash_password(password), v.get("real_name", "").strip(),
                 v.get("phone", "").strip(), v.get("email", "").strip(),
                 role_id, _int(v.get("status"), 1), now_str()))
            log_action("用户管理", "新增用户", "新增用户[%s]" % username)
            flash("用户[%s]新增成功" % username, "success")
            return redirect(url_for("admin.users"))
        return render_template("admin/user_form.html", v=_user_form_vals(form=v),
                               roles=roles, user=None, title="新增用户")
    return render_template("admin/user_form.html", v=_user_form_vals(),
                           roles=roles, user=None, title="新增用户")


@bp.route("/users/<int:uid>/edit", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("user:edit")
def user_edit(uid):
    """编辑用户（不含密码字段）。"""
    u = _user_or_404(uid)
    roles = query("SELECT * FROM roles ORDER BY id")
    if request.method == "POST":
        v = request.form
        username = v.get("username", "").strip()
        role_id = _int(v.get("role_id"))
        ok = True
        if not username:
            flash("用户名不能为空", "danger")
            ok = False
        if username and query_one(
                "SELECT id FROM users WHERE username = ? AND id != ?", (username, uid)):
            flash("用户名已存在", "danger")
            ok = False
        if not query_one("SELECT id FROM roles WHERE id = ?", (role_id,)):
            flash("请选择有效角色", "danger")
            ok = False
        if ok:
            execute(
                "UPDATE users SET username=?, real_name=?, phone=?, email=?, role_id=?, "
                "status=? WHERE id=?",
                (username, v.get("real_name", "").strip(), v.get("phone", "").strip(),
                 v.get("email", "").strip(), role_id, _int(v.get("status"), 1), uid))
            log_action("用户管理", "编辑用户", "编辑用户[%s]" % username)
            flash("用户[%s]信息已更新" % username, "success")
            return redirect(url_for("admin.users"))
        return render_template("admin/user_form.html", v=_user_form_vals(form=v),
                               roles=roles, user=u, title="编辑用户")
    return render_template("admin/user_form.html", v=_user_form_vals(u),
                           roles=roles, user=u, title="编辑用户")


@bp.route("/users/<int:uid>/reset_password", methods=["POST"])
@authlib.login_required
@authlib.perm_required("user:edit")
def user_reset_password(uid):
    """重置用户密码（新密码 ≥ 6 位）。"""
    u = _user_or_404(uid)
    new = request.form.get("password", "")
    if len(new) < 6:
        flash("新密码长度不能少于 6 位", "danger")
    else:
        execute("UPDATE users SET password_hash = ? WHERE id = ?",
                (authlib.hash_password(new), uid))
        log_action("用户管理", "重置密码", "重置用户[%s]密码" % u["username"])
        flash("用户[%s]密码已重置" % u["username"], "success")
    return redirect(url_for("admin.users"))


@bp.route("/users/<int:uid>/delete", methods=["POST"])
@authlib.login_required
@authlib.perm_required("user:delete")
def user_delete(uid):
    """删除用户：禁止删除 id=1 的内置管理员与当前登录账号自身。"""
    u = _user_or_404(uid)
    me = authlib.current_user()
    if uid == 1:
        flash("系统内置管理员账号不允许删除", "danger")
    elif uid == me["id"]:
        flash("不能删除当前登录账号", "danger")
    else:
        execute("DELETE FROM users WHERE id = ?", (uid,))
        log_action("用户管理", "删除用户", "删除用户[%s]" % u["username"])
        flash("用户[%s]已删除" % u["username"], "success")
    return redirect(url_for("admin.users"))


# ================================================================ 角色权限
def _perm_groups():
    """按 permissions.module 分组返回权限点，供授权矩阵渲染。"""
    perms = query("SELECT * FROM permissions ORDER BY module, id")
    modules = []
    for p in perms:
        if p["module"] not in modules:
            modules.append(p["module"])
    return [{"module": m, "perms": [p for p in perms if p["module"] == m]}
            for m in modules]


def _role_perm_codes(rid):
    rows = query(
        "SELECT p.code FROM role_permissions rp JOIN permissions p ON p.id = rp.permission_id "
        "WHERE rp.role_id = ?", (rid,))
    return {r["code"] for r in rows}


def _save_role_perms(rid, perm_codes):
    """全量重建角色权限：先 DELETE role_permissions WHERE role_id=? 再重新 INSERT。"""
    execute("DELETE FROM role_permissions WHERE role_id = ?", (rid,))
    if perm_codes:
        id_map = {r["code"]: r["id"] for r in query("SELECT id, code FROM permissions")}
        for code in perm_codes:
            pid = id_map.get(code)
            if pid:
                execute("INSERT INTO role_permissions (role_id, permission_id) VALUES (?,?)",
                        (rid, pid))


@bp.route("/roles")
@authlib.login_required
@authlib.perm_required("role:view")
def roles():
    """角色列表：角色名/编码/描述/用户数/权限数。"""
    rows = query(
        "SELECT r.*, "
        "(SELECT COUNT(*) FROM users u WHERE u.role_id = r.id) AS user_count, "
        "(SELECT COUNT(*) FROM role_permissions rp WHERE rp.role_id = r.id) AS perm_count "
        "FROM roles r ORDER BY r.id")
    return render_template("admin/roles_list.html", roles=rows)


@bp.route("/roles/new", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("role:edit")
def role_new():
    """新增角色：名称 + 编码（唯一）+ 描述 + 勾选权限点。"""
    if request.method == "POST":
        v = request.form
        name = v.get("name", "").strip()
        code = v.get("code", "").strip()
        ok = True
        if not name or not code:
            flash("角色名称与编码不能为空", "danger")
            ok = False
        if code and query_one("SELECT id FROM roles WHERE code = ?", (code,)):
            flash("角色编码已存在", "danger")
            ok = False
        if ok:
            rid = insert(
                "INSERT INTO roles (name, code, description, is_builtin, created_at) "
                "VALUES (?,?,?,0,?)",
                (name, code, v.get("description", "").strip(), now_str()))
            _save_role_perms(rid, request.form.getlist("perm_codes"))
            log_action("角色权限", "新增角色", "新增角色[%s]" % name)
            flash("角色[%s]新增成功" % name, "success")
            return redirect(url_for("admin.roles"))
        return render_template("admin/role_form.html",
                               role={"name": name, "code": code,
                                     "description": v.get("description", "").strip()},
                               perm_groups=_perm_groups(),
                               selected=set(request.form.getlist("perm_codes")),
                               readonly=False, title="新增角色")
    return render_template("admin/role_form.html", role=None, perm_groups=_perm_groups(),
                           selected=set(), readonly=False, title="新增角色")


@bp.route("/roles/<int:rid>/edit", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("role:edit")
def role_edit(rid):
    """编辑角色 + 权限矩阵（先删后插）。admin 角色只读展示、禁止修改。"""
    r = _role_or_404(rid)
    if r["code"] == "admin":
        if request.method == "POST":
            flash("系统管理员角色拥有全部权限，不允许修改", "danger")
            return redirect(url_for("admin.roles"))
        return render_template("admin/role_form.html", role=r, perm_groups=_perm_groups(),
                               selected=_role_perm_codes(rid), readonly=True,
                               title="查看角色权限：%s" % r["name"])
    if request.method == "POST":
        v = request.form
        name = v.get("name", "").strip()
        code = v.get("code", "").strip()
        ok = True
        if not name or not code:
            flash("角色名称与编码不能为空", "danger")
            ok = False
        if code and query_one("SELECT id FROM roles WHERE code = ? AND id != ?", (code, rid)):
            flash("角色编码已存在", "danger")
            ok = False
        if ok:
            execute("UPDATE roles SET name=?, code=?, description=? WHERE id=?",
                    (name, code, v.get("description", "").strip(), rid))
            _save_role_perms(rid, request.form.getlist("perm_codes"))
            log_action("角色权限", "编辑角色", "编辑角色[%s]及其权限" % name)
            flash("角色[%s]已保存" % name, "success")
            return redirect(url_for("admin.roles"))
        return render_template("admin/role_form.html",
                               role={"id": rid, "name": name, "code": code,
                                     "description": v.get("description", "").strip()},
                               perm_groups=_perm_groups(),
                               selected=set(request.form.getlist("perm_codes")),
                               readonly=False, title="编辑角色")
    return render_template("admin/role_form.html", role=r, perm_groups=_perm_groups(),
                           selected=_role_perm_codes(rid), readonly=False, title="编辑角色")


@bp.route("/roles/<int:rid>/delete", methods=["POST"])
@authlib.login_required
@authlib.perm_required("role:edit")
def role_delete(rid):
    """删除角色：内置角色（admin/manager/sales）禁止删除；其余需先校验无用户引用。"""
    r = _role_or_404(rid)
    if r["is_builtin"]:
        flash("内置角色不允许删除", "danger")
    else:
        user_count = query_one(
            "SELECT COUNT(*) n FROM users WHERE role_id = ?", (rid,))["n"]
        if user_count:
            flash("该角色下仍有 %d 个用户，请先调整用户角色" % user_count, "danger")
        else:
            execute("DELETE FROM role_permissions WHERE role_id = ?", (rid,))
            execute("DELETE FROM roles WHERE id = ?", (rid,))
            log_action("角色权限", "删除角色", "删除角色[%s]" % r["name"])
            flash("角色[%s]已删除" % r["name"], "success")
    return redirect(url_for("admin.roles"))


# ================================================================ 数据字典
@bp.route("/dict")
@authlib.login_required
@authlib.perm_required("dict:view")
def dict_types():
    """字典类型列表：编码/名称/条目数/描述。"""
    rows = query(
        "SELECT t.*, (SELECT COUNT(*) FROM dict_items i WHERE i.type_id = t.id) AS item_count "
        "FROM dict_types t ORDER BY t.id")
    return render_template("admin/dict_types.html", types=rows)


@bp.route("/dict/type/new", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("dict:edit")
def dict_type_new():
    if request.method == "POST":
        v = request.form
        code = v.get("code", "").strip()
        name = v.get("name", "").strip()
        ok = True
        if not code or not name:
            flash("类型编码与名称不能为空", "danger")
            ok = False
        if code and query_one("SELECT id FROM dict_types WHERE code = ?", (code,)):
            flash("类型编码已存在", "danger")
            ok = False
        if ok:
            insert("INSERT INTO dict_types (code, name, remark) VALUES (?,?,?)",
                   (code, name, v.get("remark", "").strip()))
            log_action("数据字典", "新增字典类型", "新增字典类型[%s]" % code)
            flash("字典类型[%s]新增成功" % code, "success")
            return redirect(url_for("admin.dict_types"))
        return render_template("admin/dict_type_form.html",
                               t={"code": code, "name": name,
                                  "remark": v.get("remark", "").strip()},
                               title="新增字典类型")
    return render_template("admin/dict_type_form.html", t=None, title="新增字典类型")


@bp.route("/dict/type/<int:tid>/edit", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("dict:edit")
def dict_type_edit(tid):
    t = _dict_type_or_404(tid)
    if request.method == "POST":
        v = request.form
        code = v.get("code", "").strip()
        name = v.get("name", "").strip()
        ok = True
        if not code or not name:
            flash("类型编码与名称不能为空", "danger")
            ok = False
        if code and query_one(
                "SELECT id FROM dict_types WHERE code = ? AND id != ?", (code, tid)):
            flash("类型编码已存在", "danger")
            ok = False
        if ok:
            execute("UPDATE dict_types SET code=?, name=?, remark=? WHERE id=?",
                    (code, name, v.get("remark", "").strip(), tid))
            log_action("数据字典", "编辑字典类型", "编辑字典类型[%s]" % code)
            flash("字典类型[%s]已更新" % code, "success")
            return redirect(url_for("admin.dict_types"))
        return render_template("admin/dict_type_form.html",
                               t={"id": tid, "code": code, "name": name,
                                  "remark": v.get("remark", "").strip()},
                               title="编辑字典类型")
    return render_template("admin/dict_type_form.html", t=t, title="编辑字典类型")


@bp.route("/dict/type/<int:tid>/delete", methods=["POST"])
@authlib.login_required
@authlib.perm_required("dict:edit")
def dict_type_delete(tid):
    """删除字典类型：外键 ON DELETE CASCADE，其下条目一并删除。"""
    t = _dict_type_or_404(tid)
    n = query_one("SELECT COUNT(*) n FROM dict_items WHERE type_id = ?", (tid,))["n"]
    execute("DELETE FROM dict_types WHERE id = ?", (tid,))
    log_action("数据字典", "删除字典类型", "删除字典类型[%s]（含 %d 个条目）" % (t["code"], n))
    flash("字典类型[%s]已删除（含 %d 个条目）" % (t["code"], n), "success")
    return redirect(url_for("admin.dict_types"))


@bp.route("/dict/<int:tid>/items")
@authlib.login_required
@authlib.perm_required("dict:view")
def dict_items_list(tid):
    """某字典类型的条目列表：label / sort / 状态。"""
    t = _dict_type_or_404(tid)
    items = query("SELECT * FROM dict_items WHERE type_id = ? ORDER BY sort, id", (tid,))
    return render_template("admin/dict_items.html", t=t, items=items)


@bp.route("/dict/items/new", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("dict:edit")
def dict_item_new():
    """新增字典条目（?tid= 指定类型；表单带隐藏 type_id 兜底）。"""
    tid = request.args.get("tid", "").strip() or request.form.get("type_id", "").strip()
    t = None
    if tid:
        try:
            t = _dict_type_or_404(int(tid))
        except ValueError:
            abort(404)
    if request.method == "POST":
        label = request.form.get("label", "").strip()
        if not t:
            flash("缺少字典类型参数", "danger")
        elif not label:
            flash("条目名称不能为空", "danger")
        else:
            insert("INSERT INTO dict_items (type_id, label, sort, enabled) VALUES (?,?,?,?)",
                   (t["id"], label, _int(request.form.get("sort")),
                    _int(request.form.get("enabled"), 1)))
            log_action("数据字典", "新增字典条目",
                       "类型[%s]新增条目[%s]" % (t["code"], label))
            flash("条目[%s]新增成功" % label, "success")
            return redirect(url_for("admin.dict_items_list", tid=t["id"]))
    return render_template("admin/dict_item_form.html", t=t, item=None, title="新增字典条目")


@bp.route("/dict/items/<int:iid>/edit", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("dict:edit")
def dict_item_edit(iid):
    item = query_one("SELECT * FROM dict_items WHERE id = ?", (iid,))
    if not item:
        abort(404)
    t = _dict_type_or_404(item["type_id"])
    if request.method == "POST":
        label = request.form.get("label", "").strip()
        if not label:
            flash("条目名称不能为空", "danger")
        else:
            execute("UPDATE dict_items SET label=?, sort=?, enabled=? WHERE id=?",
                    (label, _int(request.form.get("sort")),
                     _int(request.form.get("enabled"), 1), iid))
            log_action("数据字典", "编辑字典条目",
                       "类型[%s]编辑条目[%s]" % (t["code"], label))
            flash("条目[%s]已更新" % label, "success")
            return redirect(url_for("admin.dict_items_list", tid=t["id"]))
    return render_template("admin/dict_item_form.html", t=t, item=item, title="编辑字典条目")


@bp.route("/dict/items/<int:iid>/delete", methods=["POST"])
@authlib.login_required
@authlib.perm_required("dict:edit")
def dict_item_delete(iid):
    item = query_one("SELECT * FROM dict_items WHERE id = ?", (iid,))
    if not item:
        abort(404)
    t = _dict_type_or_404(item["type_id"])
    execute("DELETE FROM dict_items WHERE id = ?", (iid,))
    log_action("数据字典", "删除字典条目",
               "类型[%s]删除条目[%s]" % (t["code"], item["label"]))
    flash("条目[%s]已删除" % item["label"], "success")
    return redirect(url_for("admin.dict_items_list", tid=t["id"]))


# ================================================================ 操作日志
@bp.route("/logs")
@authlib.login_required
@authlib.perm_required("log:view")
def logs():
    """操作日志列表：模块/动作/用户关键词/起止日期筛选 + 分页。"""
    module = request.args.get("module", "").strip()
    action = request.args.get("action", "").strip()
    kw = request.args.get("keyword", "").strip()
    start = request.args.get("start", "").strip()
    end = request.args.get("end", "").strip()
    where, args = [], []
    if module:
        where.append("module = ?")
        args.append(module)
    if action:
        where.append("action LIKE ?")
        args.append("%%%s%%" % action)
    if kw:
        where.append("(username LIKE ? OR detail LIKE ?)")
        args += ["%%%s%%" % kw] * 2
    if start:
        where.append("created_at >= ?")
        args.append(start + " 00:00:00")
    if end:
        where.append("created_at <= ?")
        args.append(end + " 23:59:59")
    wsql = (" WHERE " + " AND ".join(where)) if where else ""
    total = query_one("SELECT COUNT(*) n FROM operation_logs" + wsql, args)["n"]
    pg = paginate(total, get_page_args())
    rows = query("SELECT * FROM operation_logs" + wsql +
                 " ORDER BY id DESC LIMIT ? OFFSET ?",
                 args + [pg["per_page"], pg["offset"]])
    modules = query("SELECT DISTINCT module FROM operation_logs WHERE module != '' ORDER BY module")
    return render_template("admin/logs_list.html", logs=rows, pg=pg,
                           modules=modules, f=request.args.to_dict())


@bp.route("/logs/clear", methods=["POST"])
@authlib.login_required
@authlib.perm_required("log:view")
def logs_clear():
    """清空全部操作日志：仅 role_code == 'admin' 可执行（has_perm 之外再判一次）。"""
    u = authlib.current_user()
    if u.get("role_code") != "admin":
        flash("仅系统管理员可以清空操作日志", "danger")
    else:
        execute("DELETE FROM operation_logs")
        log_action("操作日志", "清空日志", "清空全部操作日志")
        flash("操作日志已清空", "success")
    return redirect(url_for("admin.logs"))


# ================================================================ 文件管理
@bp.route("/files")
@authlib.login_required
@authlib.perm_required("file:view")
def files():
    """文件列表：原文件名/大小/上传人/时间/下载次数。"""
    _ensure_download_count()
    rows = query(
        "SELECT f.*, u.real_name AS uploader_name, u.username AS uploader_username "
        "FROM files f LEFT JOIN users u ON f.uploader_id = u.id ORDER BY f.id DESC")
    return render_template("admin/files_list.html", files=rows, human_size=_human_size,
                           allowed_exts=sorted(config.ALLOWED_UPLOAD_EXTS),
                           max_mb=config.MAX_UPLOAD_SIZE // 1024 // 1024)


@bp.errorhandler(413)
def _too_large(e):
    """文件超过 MAX_CONTENT_LENGTH（app 已全局设置）时给出友好提示。"""
    flash("上传失败：文件大小超过限制（最大 %dMB）" % (config.MAX_UPLOAD_SIZE // 1024 // 1024),
          "danger")
    return redirect(url_for("admin.files"))


@bp.route("/files/upload", methods=["POST"])
@authlib.login_required
@authlib.perm_required("file:upload")
def file_upload():
    """上传文件：字段名 file；校验扩展名；保存名 = uuid4().hex + 原扩展名，存 config.UPLOAD_DIR。"""
    f = request.files.get("file")
    if not f or not f.filename:
        flash("请选择要上传的文件", "danger")
    else:
        ext = os.path.splitext(f.filename)[1].lstrip(".").lower()
        if ext not in config.ALLOWED_UPLOAD_EXTS:
            flash("不支持的文件类型：%s" % (("." + ext) if ext else "（无扩展名）"), "danger")
        else:
            os.makedirs(config.UPLOAD_DIR, exist_ok=True)
            stored = uuid.uuid4().hex + ("." + ext if ext else "")
            path = os.path.join(config.UPLOAD_DIR, stored)
            f.save(path)
            size = os.path.getsize(path)
            insert(
                "INSERT INTO files (filename, stored_name, size, uploader_id, created_at) "
                "VALUES (?,?,?,?,?)",
                (f.filename, stored, size, authlib.current_user()["id"], now_str()))
            log_action("文件管理", "上传文件",
                       "上传文件[%s]（%s）" % (f.filename, _human_size(size)))
            flash("文件[%s]上传成功" % f.filename, "success")
    return redirect(url_for("admin.files"))


@bp.route("/files/<int:fid>/download")
@authlib.login_required
@authlib.perm_required("file:view")
def file_download(fid):
    """下载文件：send_file 绝对路径 + as_attachment，下载次数 +1。"""
    f = _file_or_404(fid)
    path = os.path.join(config.UPLOAD_DIR, f["stored_name"])
    if not os.path.isfile(path):
        flash("文件不存在或已被删除", "danger")
        return redirect(url_for("admin.files"))
    _ensure_download_count()
    execute("UPDATE files SET download_count = download_count + 1 WHERE id = ?", (fid,))
    log_action("文件管理", "下载文件", "下载文件[%s]" % f["filename"])
    return send_file(path, as_attachment=True, download_name=f["filename"])


@bp.route("/files/<int:fid>/delete", methods=["POST"])
@authlib.login_required
@authlib.perm_required("file:delete")
def file_delete(fid):
    """删除文件：先删磁盘文件再删记录。"""
    f = _file_or_404(fid)
    path = os.path.join(config.UPLOAD_DIR, f["stored_name"])
    if os.path.isfile(path):
        try:
            os.remove(path)
        except OSError:
            pass
    execute("DELETE FROM files WHERE id = ?", (fid,))
    log_action("文件管理", "删除文件", "删除文件[%s]" % f["filename"])
    flash("文件[%s]已删除" % f["filename"], "success")
    return redirect(url_for("admin.files"))
