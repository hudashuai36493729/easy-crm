# -*- coding: utf-8 -*-
"""客户扩展域：联系人 / 跟进记录 / 客户关怀 / 客户转移 / 客户流失。
- 端点约定：contact_create / followup_create 被 templates/customers/detail.html 以
  url_for("customer_ext.xxx", customer_id=...) 引用，函数名与路由路径绝不能改。
- 写操作规范：执行 SQL -> log_action -> flash -> redirect（对齐 customers.py 黄金样板）。
- 流失处理：按客户最新一条流失记录的类型决定下一步动作（流失预警->暂缓流失，暂缓流失->确认流失），
  转移与流失状态变更使用同一连接上的两条 SQL 再统一 commit，保证原子性。
"""
from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   url_for)

from .. import auth as authlib
from ..db import execute, get_db, insert, query, query_one
from ..utils import (dict_items, get_page_args, log_action, now_str, paginate,
                     today_str)

bp = Blueprint("customer_ext", __name__)

# 流失类型（与 schema.sql loss_records.type 注释及 seed.py 保持一致）
LOSS_TYPES = ["流失预警", "暂缓流失", "确认流失"]


# ------------------------------------------------------------------ 小工具
def _as_int(v, default=0):
    """表单/查询参数安全转 int，非法返回默认值。"""
    try:
        return int(str(v).strip() or default)
    except (TypeError, ValueError):
        return default


def _pick(source, key):
    """从 sqlite Row 或表单（dict-like）取值，None 统一返回空串。"""
    try:
        val = source.get(key)
    except AttributeError:
        val = source[key] if key in source.keys() else None
    return "" if val is None else val


def _customer_choices():
    """客户下拉数据（新增表单用，按 id 倒序）。D13：sales 只能选自己负责的客户。"""
    scope_sql, scope_args = authlib.data_scope()
    if scope_sql:
        return query("SELECT c.id, c.name FROM customers c WHERE " + scope_sql +
                     " ORDER BY c.id DESC", scope_args)
    return query("SELECT id, name FROM customers ORDER BY id DESC")


def _contact_choices(prefer_customer=0):
    """联系人下拉数据，选项文案带客户名；预选客户的联系人排在前面。D13：sales 只见自己客户的联系人。"""
    scope_sql, scope_args = authlib.data_scope()
    scope_where = (" AND " + scope_sql) if scope_sql else ""
    return query(
        "SELECT ct.id, ct.name, c.name AS customer_name FROM contacts ct "
        "LEFT JOIN customers c ON ct.customer_id = c.id "
        "WHERE 1=1" + scope_where +
        " ORDER BY CASE WHEN ct.customer_id = ? THEN 0 ELSE 1 END, ct.id",
        scope_args + [prefer_customer],
    )


def _back_redirect(default_endpoint):
    """新增保存后的跳转：请求带 ?customer_id= 时回该客户详情页，否则回列表。"""
    cid = _as_int(request.args.get("customer_id"))
    if cid:
        return redirect(url_for("customers.detail", cid=cid))
    return redirect(url_for(default_endpoint))


def _next_time_in(s):
    """datetime-local 值转数据库字符串（YYYY-MM-DD HH:MM:SS），空返回 None。"""
    s = (s or "").strip()
    if not s:
        return None
    if "T" in s:
        s = s.replace("T", " ")
        if len(s) == 16:
            s += ":00"
    elif len(s) == 10:
        s += " 00:00:00"
    return s


def _next_time_out(s):
    """数据库时间字符串转 datetime-local 显示值（YYYY-MM-DDTHH:MM）。"""
    if not s:
        return ""
    return s.replace(" ", "T")[:16]


def _contact_vals(source):
    v = {k: str(_pick(source, k)).strip() for k in
         ("customer_id", "name", "gender", "position", "phone", "email", "qq",
          "wechat", "remark")}
    is_main = str(_pick(source, "is_main"))
    v["is_main"] = "1" if is_main in ("1", "on", "true") else "0"
    return v


def _followup_vals(source):
    v = {k: str(_pick(source, k)).strip() for k in
         ("customer_id", "contact_id", "method", "content")}
    v["next_time"] = _next_time_out(_pick(source, "next_time"))
    return v


def _care_vals(source):
    return {k: str(_pick(source, k)).strip() for k in
            ("customer_id", "type", "content", "care_date")}


def _transfer_vals(source):
    return {k: str(_pick(source, k)).strip() for k in
            ("customer_id", "to_user_id", "reason")}


# ---------------------------------------------------------------- 联系人
@bp.route("/contacts")
@authlib.login_required
@authlib.perm_required("contact:view")
def contact_index():
    """联系人列表：搜索 关键词（姓名/电话/邮箱）+ 客户名称关键词。"""
    kw = request.args.get("keyword", "").strip()
    ckw = request.args.get("customer", "").strip()
    where, args = [], []
    if kw:
        where.append("(ct.name LIKE ? OR ct.phone LIKE ? OR ct.email LIKE ?)")
        args += ["%%%s%%" % kw] * 3
    if ckw:
        where.append("c.name LIKE ?")
        args.append("%%%s%%" % ckw)
    scope_sql, scope_args = authlib.data_scope()
    if scope_sql:
        where.append(scope_sql)
        args += scope_args
    wsql = (" WHERE " + " AND ".join(where)) if where else ""
    total = query_one(
        "SELECT COUNT(*) n FROM contacts ct LEFT JOIN customers c "
        "ON ct.customer_id = c.id" + wsql, args)["n"]
    page = get_page_args()
    pg = paginate(total, page)
    rows = query(
        "SELECT ct.*, c.name AS customer_name FROM contacts ct "
        "LEFT JOIN customers c ON ct.customer_id = c.id" + wsql +
        " ORDER BY ct.id DESC LIMIT ? OFFSET ?",
        args + [pg["per_page"], pg["offset"]])
    return render_template("customer_ext/contacts_list.html", contacts=rows,
                           pg=pg, f=request.args.to_dict())


@bp.route("/contacts/new", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("contact:create")
def contact_create():
    """新增联系人（端点名被客户详情页引用，不可改）。支持 ?customer_id= 预选客户。"""
    preselect = _as_int(request.args.get("customer_id"))
    v = _contact_vals({})
    if preselect:
        v["customer_id"] = str(preselect)
    if request.method == "POST":
        v = _contact_vals(request.form)
        cid = _as_int(v["customer_id"])
        name = v["name"]
        if not cid or not query_one("SELECT id FROM customers WHERE id = ?", (cid,)):
            flash("请选择所属客户", "danger")
        elif not name:
            flash("联系人姓名不能为空", "danger")
        else:
            authlib.ensure_customer_owner(cid)  # D13：销售只能给负责的客户建联系人
            insert(
                "INSERT INTO contacts (customer_id, name, gender, position, phone, "
                "email, qq, wechat, is_main, remark, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (cid, name, v["gender"], v["position"], v["phone"], v["email"],
                 v["qq"], v["wechat"], 1 if v["is_main"] == "1" else 0,
                 v["remark"], now_str()))
            log_action("客户管理", "新增联系人", "新增联系人[%s]" % name)
            flash("联系人新增成功", "success")
            return _back_redirect("customer_ext.contact_index")
    return render_template("customer_ext/contact_form.html", title="新增联系人",
                           v=v, customers=_customer_choices())


@bp.route("/contacts/<int:id>/edit", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("contact:edit")
def contact_edit(id):
    ct = query_one("SELECT * FROM contacts WHERE id = ?", (id,))
    if not ct:
        abort(404)
    authlib.ensure_customer_owner(ct["customer_id"])  # D13
    v = _contact_vals(ct)
    if request.method == "POST":
        v = _contact_vals(request.form)
        cid = _as_int(v["customer_id"])
        name = v["name"]
        if not cid or not query_one("SELECT id FROM customers WHERE id = ?", (cid,)):
            flash("请选择所属客户", "danger")
        elif not name:
            flash("联系人姓名不能为空", "danger")
        else:
            authlib.ensure_customer_owner(cid)  # D13：不可转移到他人负责的客户
            execute(
                "UPDATE contacts SET customer_id=?, name=?, gender=?, position=?, "
                "phone=?, email=?, qq=?, wechat=?, is_main=?, remark=? WHERE id=?",
                (cid, name, v["gender"], v["position"], v["phone"], v["email"],
                 v["qq"], v["wechat"], 1 if v["is_main"] == "1" else 0,
                 v["remark"], id))
            log_action("客户管理", "编辑联系人", "编辑联系人[%s]" % name)
            flash("联系人已更新", "success")
            return redirect(url_for("customer_ext.contact_index"))
    return render_template("customer_ext/contact_form.html", title="编辑联系人",
                           v=v, customers=_customer_choices())


@bp.route("/contacts/<int:id>/delete", methods=["POST"])
@authlib.login_required
@authlib.perm_required("contact:delete")
def contact_delete(id):
    ct = query_one("SELECT * FROM contacts WHERE id = ?", (id,))
    if not ct:
        abort(404)
    authlib.ensure_customer_owner(ct["customer_id"])  # D13
    execute("DELETE FROM contacts WHERE id = ?", (id,))
    log_action("客户管理", "删除联系人", "删除联系人[%s]" % ct["name"])
    flash("联系人已删除", "success")
    return redirect(url_for("customer_ext.contact_index"))


# ---------------------------------------------------------------- 跟进记录
@bp.route("/followups")
@authlib.login_required
@authlib.perm_required("followup:view")
def followup_index():
    """跟进记录列表：筛选 客户关键词 + 跟进方式。"""
    kw = request.args.get("keyword", "").strip()
    method = request.args.get("method", "").strip()
    where, args = [], []
    if kw:
        where.append("c.name LIKE ?")
        args.append("%%%s%%" % kw)
    if method:
        where.append("f.method = ?")
        args.append(method)
    scope_sql, scope_args = authlib.data_scope()
    if scope_sql:
        where.append(scope_sql)
        args += scope_args
    wsql = (" WHERE " + " AND ".join(where)) if where else ""
    base = ("FROM followups f LEFT JOIN customers c ON f.customer_id = c.id "
            "LEFT JOIN users u ON f.user_id = u.id "
            "LEFT JOIN contacts ct ON f.contact_id = ct.id")
    total = query_one("SELECT COUNT(*) n " + base + wsql, args)["n"]
    page = get_page_args()
    pg = paginate(total, page)
    rows = query(
        "SELECT f.*, c.name AS customer_name, u.real_name AS user_name, "
        "ct.name AS contact_name " + base + wsql +
        " ORDER BY f.id DESC LIMIT ? OFFSET ?",
        args + [pg["per_page"], pg["offset"]])
    return render_template("customer_ext/followups_list.html", followups=rows,
                           pg=pg, f=request.args.to_dict(),
                           methods=dict_items("followup_method"))


@bp.route("/followups/new", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("followup:create")
def followup_create():
    """新增跟进记录（端点名被客户详情页引用，不可改）。支持 ?customer_id= 预选客户。"""
    preselect = _as_int(request.args.get("customer_id"))
    v = _followup_vals({})
    if preselect:
        v["customer_id"] = str(preselect)
    if request.method == "POST":
        v = _followup_vals(request.form)
        cid = _as_int(v["customer_id"])
        customer = query_one("SELECT id, name FROM customers WHERE id = ?",
                             (cid,)) if cid else None
        if not customer:
            flash("请选择所属客户", "danger")
        elif not v["content"]:
            flash("跟进内容不能为空", "danger")
        else:
            authlib.ensure_customer_owner(cid)  # D13
            insert(
                "INSERT INTO followups (customer_id, contact_id, user_id, method, "
                "content, next_time, created_at) VALUES (?,?,?,?,?,?,?)",
                (cid, _as_int(v["contact_id"]) or None,
                 authlib.current_user()["id"], v["method"], v["content"],
                 _next_time_in(v["next_time"]), now_str()))
            log_action("客户管理", "新增跟进",
                       "新增跟进记录（客户[%s]，方式：%s）"
                       % (customer["name"], v["method"] or "未注明"))
            flash("跟进记录新增成功", "success")
            return _back_redirect("customer_ext.followup_index")
    return render_template("customer_ext/followup_form.html", title="新增跟进记录",
                           v=v, customers=_customer_choices(),
                           contacts=_contact_choices(preselect),
                           methods=dict_items("followup_method"))


@bp.route("/followups/<int:id>/edit", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("followup:edit")
def followup_edit(id):
    fu = query_one("SELECT * FROM followups WHERE id = ?", (id,))
    if not fu:
        abort(404)
    authlib.ensure_customer_owner(fu["customer_id"])  # D13
    v = _followup_vals(fu)
    if request.method == "POST":
        v = _followup_vals(request.form)
        cid = _as_int(v["customer_id"])
        customer = query_one("SELECT id, name FROM customers WHERE id = ?",
                             (cid,)) if cid else None
        if not customer:
            flash("请选择所属客户", "danger")
        elif not v["content"]:
            flash("跟进内容不能为空", "danger")
        else:
            authlib.ensure_customer_owner(cid)  # D13
            execute(
                "UPDATE followups SET customer_id=?, contact_id=?, method=?, "
                "content=?, next_time=? WHERE id=?",
                (cid, _as_int(v["contact_id"]) or None, v["method"], v["content"],
                 _next_time_in(v["next_time"]), id))
            log_action("客户管理", "编辑跟进",
                       "编辑跟进记录#%d（客户[%s]）" % (id, customer["name"]))
            flash("跟进记录已更新", "success")
            return redirect(url_for("customer_ext.followup_index"))
    return render_template("customer_ext/followup_form.html", title="编辑跟进记录",
                           v=v, customers=_customer_choices(),
                           contacts=_contact_choices(_as_int(v["customer_id"])),
                           methods=dict_items("followup_method"))


@bp.route("/followups/<int:id>/delete", methods=["POST"])
@authlib.login_required
@authlib.perm_required("followup:delete")
def followup_delete(id):
    fu = query_one("SELECT f.*, c.name AS customer_name FROM followups f "
                   "LEFT JOIN customers c ON f.customer_id = c.id "
                   "WHERE f.id = ?", (id,))
    if not fu:
        abort(404)
    authlib.ensure_customer_owner(fu["customer_id"])  # D13
    execute("DELETE FROM followups WHERE id = ?", (id,))
    log_action("客户管理", "删除跟进",
               "删除跟进记录#%d（客户[%s]）" % (id, fu["customer_name"] or "-"))
    flash("跟进记录已删除", "success")
    return redirect(url_for("customer_ext.followup_index"))


# ---------------------------------------------------------------- 客户关怀
@bp.route("/cares")
@authlib.login_required
@authlib.perm_required("care:view")
def care_index():
    """客户关怀列表：筛选 客户关键词 + 关怀类型。"""
    kw = request.args.get("keyword", "").strip()
    ctype = request.args.get("type", "").strip()
    where, args = [], []
    if kw:
        where.append("c.name LIKE ?")
        args.append("%%%s%%" % kw)
    if ctype:
        where.append("ca.type = ?")
        args.append(ctype)
    scope_sql, scope_args = authlib.data_scope()
    if scope_sql:
        where.append(scope_sql)
        args += scope_args
    wsql = (" WHERE " + " AND ".join(where)) if where else ""
    base = ("FROM cares ca LEFT JOIN customers c ON ca.customer_id = c.id "
            "LEFT JOIN users u ON ca.user_id = u.id")
    total = query_one("SELECT COUNT(*) n " + base + wsql, args)["n"]
    page = get_page_args()
    pg = paginate(total, page)
    rows = query(
        "SELECT ca.*, c.name AS customer_name, u.real_name AS user_name " +
        base + wsql + " ORDER BY ca.id DESC LIMIT ? OFFSET ?",
        args + [pg["per_page"], pg["offset"]])
    return render_template("customer_ext/cares_list.html", cares=rows, pg=pg,
                           f=request.args.to_dict(), types=dict_items("care_type"))


@bp.route("/cares/new", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("care:create")
def care_create():
    """新增客户关怀。支持 ?customer_id= 预选客户；关怀日期默认今天。"""
    preselect = _as_int(request.args.get("customer_id"))
    v = _care_vals({})
    v["care_date"] = today_str()
    if preselect:
        v["customer_id"] = str(preselect)
    if request.method == "POST":
        v = _care_vals(request.form)
        cid = _as_int(v["customer_id"])
        customer = query_one("SELECT id, name FROM customers WHERE id = ?",
                             (cid,)) if cid else None
        if not customer:
            flash("请选择所属客户", "danger")
        elif not v["content"]:
            flash("关怀内容不能为空", "danger")
        elif not v["care_date"]:
            flash("请选择关怀日期", "danger")
        else:
            authlib.ensure_customer_owner(cid)  # D13
            insert(
                "INSERT INTO cares (customer_id, user_id, type, content, care_date, "
                "created_at) VALUES (?,?,?,?,?,?)",
                (cid, authlib.current_user()["id"], v["type"], v["content"],
                 v["care_date"], now_str()))
            log_action("客户管理", "新增关怀",
                       "新增客户关怀（客户[%s]，类型：%s）"
                       % (customer["name"], v["type"] or "未注明"))
            flash("客户关怀新增成功", "success")
            return _back_redirect("customer_ext.care_index")
    return render_template("customer_ext/care_form.html", title="新增客户关怀",
                           v=v, customers=_customer_choices(),
                           types=dict_items("care_type"))


@bp.route("/cares/<int:id>/edit", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("care:edit")
def care_edit(id):
    ca = query_one("SELECT * FROM cares WHERE id = ?", (id,))
    if not ca:
        abort(404)
    authlib.ensure_customer_owner(ca["customer_id"])  # D13
    v = _care_vals(ca)
    if request.method == "POST":
        v = _care_vals(request.form)
        cid = _as_int(v["customer_id"])
        customer = query_one("SELECT id, name FROM customers WHERE id = ?",
                             (cid,)) if cid else None
        if not customer:
            flash("请选择所属客户", "danger")
        elif not v["content"]:
            flash("关怀内容不能为空", "danger")
        elif not v["care_date"]:
            flash("请选择关怀日期", "danger")
        else:
            authlib.ensure_customer_owner(cid)  # D13
            execute(
                "UPDATE cares SET customer_id=?, type=?, content=?, care_date=? "
                "WHERE id=?",
                (cid, v["type"], v["content"], v["care_date"], id))
            log_action("客户管理", "编辑关怀",
                       "编辑客户关怀#%d（客户[%s]）" % (id, customer["name"]))
            flash("客户关怀已更新", "success")
            return redirect(url_for("customer_ext.care_index"))
    return render_template("customer_ext/care_form.html", title="编辑客户关怀",
                           v=v, customers=_customer_choices(),
                           types=dict_items("care_type"))


@bp.route("/cares/<int:id>/delete", methods=["POST"])
@authlib.login_required
@authlib.perm_required("care:delete")
def care_delete(id):
    ca = query_one("SELECT ca.*, c.name AS customer_name FROM cares ca "
                   "LEFT JOIN customers c ON ca.customer_id = c.id "
                   "WHERE ca.id = ?", (id,))
    if not ca:
        abort(404)
    authlib.ensure_customer_owner(ca["customer_id"])  # D13
    execute("DELETE FROM cares WHERE id = ?", (id,))
    log_action("客户管理", "删除关怀",
               "删除客户关怀#%d（客户[%s]）" % (id, ca["customer_name"] or "-"))
    flash("客户关怀已删除", "success")
    return redirect(url_for("customer_ext.care_index"))


# ---------------------------------------------------------------- 客户转移
@bp.route("/transfers")
@authlib.login_required
@authlib.perm_required("customer:transfer")
def transfer_index():
    """客户转移列表：客户、原负责人、新负责人、原因、操作人、时间。"""
    total = query_one("SELECT COUNT(*) n FROM transfers")["n"]
    page = get_page_args()
    pg = paginate(total, page)
    rows = query(
        "SELECT t.*, c.name AS customer_name, u1.real_name AS from_name, "
        "u2.real_name AS to_name, ub.username AS by_name FROM transfers t "
        "LEFT JOIN customers c ON t.customer_id = c.id "
        "LEFT JOIN users u1 ON t.from_user_id = u1.id "
        "LEFT JOIN users u2 ON t.to_user_id = u2.id "
        "LEFT JOIN users ub ON t.transfer_by = ub.id "
        "ORDER BY t.id DESC LIMIT ? OFFSET ?",
        (pg["per_page"], pg["offset"]))
    return render_template("customer_ext/transfers_list.html", transfers=rows,
                           pg=pg, f=request.args.to_dict())


@bp.route("/transfers/new", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("customer:transfer")
def transfer_create():
    """新增客户转移：同事务插入转移记录 + 更新客户负责人。支持 ?customer_id= 预选客户。"""
    preselect = _as_int(request.args.get("customer_id"))
    users = query("SELECT id, real_name, username FROM users WHERE status=1 ORDER BY id")
    v = _transfer_vals({})
    if preselect:
        v["customer_id"] = str(preselect)
    if request.method == "POST":
        v = _transfer_vals(request.form)
        cid = _as_int(v["customer_id"])
        to_uid = _as_int(v["to_user_id"])
        customer = query_one("SELECT * FROM customers WHERE id = ?", (cid,)) if cid else None
        if not customer:
            flash("请选择要转移的客户", "danger")
        elif not to_uid or not query_one(
                "SELECT id FROM users WHERE id = ? AND status = 1", (to_uid,)):
            flash("请选择新负责人", "danger")
        else:
            now = now_str()
            db = get_db()
            db.execute(
                "INSERT INTO transfers (customer_id, from_user_id, to_user_id, reason, "
                "transfer_by, created_at) VALUES (?,?,?,?,?,?)",
                (cid, customer["owner_id"], to_uid, v["reason"],
                 authlib.current_user()["id"], now))
            db.execute("UPDATE customers SET owner_id = ?, updated_at = ? WHERE id = ?",
                       (to_uid, now, cid))
            db.commit()
            log_action("客户管理", "转移客户",
                       "客户[%s] 负责人转移为用户#%d" % (customer["name"], to_uid))
            flash("客户转移成功，负责人已更新", "success")
            return _back_redirect("customer_ext.transfer_index")
    return render_template("customer_ext/transfer_form.html", title="新增客户转移",
                           v=v, customers=_customer_choices(), users=users)


# ---------------------------------------------------------------- 客户流失
@bp.route("/loss")
@authlib.login_required
@authlib.perm_required("loss:view")
def loss_index():
    """客户流失列表：每个客户展示最新一条流失记录（类型/原因/操作人/时间）。"""
    ftype = request.args.get("type", "").strip()
    kw = request.args.get("keyword", "").strip()
    base = ("FROM loss_records lr JOIN customers c ON lr.customer_id = c.id "
            "LEFT JOIN users u ON lr.operator_id = u.id")
    where, args = [], []
    if ftype:
        where.append("lr.type = ?")
        args.append(ftype)
    if kw:
        where.append("c.name LIKE ?")
        args.append("%%%s%%" % kw)
    scope_sql, scope_args = authlib.data_scope()
    if scope_sql:
        where.append(scope_sql)
        args += scope_args
    wsql = " WHERE lr.id IN (SELECT MAX(id) FROM loss_records GROUP BY customer_id)"
    if where:
        wsql += " AND " + " AND ".join(where)
    total = query_one("SELECT COUNT(*) n " + base + wsql, args)["n"]
    page = get_page_args()
    pg = paginate(total, page)
    rows = query(
        "SELECT lr.*, c.name AS customer_name, c.status AS customer_status, "
        "u.username AS operator_name " + base + wsql +
        " ORDER BY lr.id DESC LIMIT ? OFFSET ?",
        args + [pg["per_page"], pg["offset"]])
    return render_template("customer_ext/loss_list.html", records=rows, pg=pg,
                           f=request.args.to_dict(), loss_types=LOSS_TYPES)


def _loss_latest(customer_id):
    return query_one(
        "SELECT id, type FROM loss_records WHERE customer_id = ? "
        "ORDER BY id DESC LIMIT 1", (customer_id,))


@bp.route("/loss/<int:rid>/release", methods=["POST"])
@authlib.login_required
@authlib.perm_required("loss:manage")
def loss_release(rid):
    """暂缓流失：对最新记录为「流失预警」的客户插入「暂缓流失」记录并更新客户状态。"""
    rec = query_one("SELECT * FROM loss_records WHERE id = ?", (rid,))
    if not rec:
        abort(404)
    customer = query_one("SELECT * FROM customers WHERE id = ?", (rec["customer_id"],))
    if not customer:
        abort(404)
    latest = _loss_latest(rec["customer_id"])
    if (latest and latest["id"] == rid and rec["type"] == "流失预警"
            and customer["status"] in ("正常", "流失预警")):
        reason = request.form.get("reason", "").strip() or rec["reason"] or "人工暂缓"
        now = now_str()
        db = get_db()
        db.execute(
            "INSERT INTO loss_records (customer_id, type, reason, operator_id, "
            "created_at) VALUES (?,?,?,?,?)",
            (rec["customer_id"], "暂缓流失", reason,
             authlib.current_user()["id"], now))
        db.execute("UPDATE customers SET status = '暂缓流失', updated_at = ? WHERE id = ?",
                   (now, rec["customer_id"]))
        db.commit()
        log_action("客户管理", "暂缓流失", "客户[%s] 执行暂缓流失" % customer["name"])
        flash("已执行暂缓流失，客户状态更新为「暂缓流失」", "success")
    else:
        flash("当前客户状态不允许暂缓流失（需最新记录为「流失预警」）", "danger")
    return redirect(url_for("customer_ext.loss_index"))


@bp.route("/loss/<int:rid>/confirm", methods=["POST"])
@authlib.login_required
@authlib.perm_required("loss:manage")
def loss_confirm(rid):
    """确认流失：对最新记录为「暂缓流失」的客户插入「确认流失」记录并更新客户状态。"""
    rec = query_one("SELECT * FROM loss_records WHERE id = ?", (rid,))
    if not rec:
        abort(404)
    customer = query_one("SELECT * FROM customers WHERE id = ?", (rec["customer_id"],))
    if not customer:
        abort(404)
    latest = _loss_latest(rec["customer_id"])
    if (latest and latest["id"] == rid and rec["type"] == "暂缓流失"
            and customer["status"] == "暂缓流失"):
        reason = request.form.get("reason", "").strip() or rec["reason"] or "人工确认流失"
        now = now_str()
        db = get_db()
        db.execute(
            "INSERT INTO loss_records (customer_id, type, reason, operator_id, "
            "created_at) VALUES (?,?,?,?,?)",
            (rec["customer_id"], "确认流失", reason,
             authlib.current_user()["id"], now))
        db.execute("UPDATE customers SET status = '已流失', updated_at = ? WHERE id = ?",
                   (now, rec["customer_id"]))
        db.commit()
        log_action("客户管理", "确认流失", "客户[%s] 执行确认流失" % customer["name"])
        flash("已确认流失，客户状态更新为「已流失」", "success")
    else:
        flash("当前客户状态不允许确认流失（需最新记录为「暂缓流失」）", "danger")
    return redirect(url_for("customer_ext.loss_index"))
