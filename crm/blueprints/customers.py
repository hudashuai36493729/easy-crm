# -*- coding: utf-8 -*-
"""客户域（黄金样板模块）：客户列表/新增/编辑/删除/详情/分配负责人/Excel 导出。
其他模块的实现均以此文件为规范：装饰器顺序 login_required -> perm_required，
列表 = 搜索过滤 + 分页，变更操作 = 写日志 + flash。"""
import io

from openpyxl import Workbook
from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   send_file, url_for)

from .. import auth as authlib
from ..db import execute, insert, query, query_one
from ..utils import dict_items, fmt_money, get_page_args, log_action, now_str, paginate, today_str

bp = Blueprint("customers", __name__)


def _filter_params():
    kw = request.args.get("keyword", "").strip()
    industry = request.args.get("industry", "").strip()
    level = request.args.get("level", "").strip()
    status = request.args.get("status", "").strip()
    owner = request.args.get("owner_id", "").strip()
    where, args = [], []
    if kw:
        where.append("(c.name LIKE ? OR c.phone LIKE ? OR c.region LIKE ?)")
        args += ["%%%s%%" % kw] * 3
    if industry:
        where.append("c.industry = ?")
        args.append(industry)
    if level:
        where.append("c.level = ?")
        args.append(level)
    if status:
        where.append("c.status = ?")
        args.append(status)
    if owner:
        where.append("c.owner_id = ?")
        args.append(int(owner))
    scope_sql, scope_args = authlib.data_scope()
    if scope_sql:
        where.append(scope_sql)
        args += scope_args
    wsql = (" WHERE " + " AND ".join(where)) if where else ""
    return wsql, args


def _get_or_404(cid):
    c = query_one("SELECT * FROM customers WHERE id = ?", (cid,))
    if not c:
        abort(404)
    return c


def _form_values(c=None):
    """表单下拉数据 + 提交值解析，新增/编辑共用。
    数据级权限（D13）：sales 角色的负责人下拉只有自己，新增/编辑强制归属本人。"""
    me = authlib.current_user()
    if me and me["role_code"] == "sales":
        owners = [{"id": me["id"], "real_name": me["real_name"],
                   "username": me["username"]}]
    else:
        owners = query("SELECT id, real_name, username FROM users WHERE status=1 ORDER BY id")
    vals = {
        "name": "", "industry": "", "level": "普通客户", "source": "", "region": "",
        "address": "", "phone": "", "email": "", "website": "", "owner_id": "",
        "status": "正常", "credit_level": "", "remark": "",
    }
    if c:
        vals = {k: (c[k] if c[k] is not None else "") for k in vals}
    return {
        "owners": owners,
        "levels": dict_items("customer_level"),
        "sources": dict_items("customer_source"),
        "industries": dict_items("customer_industry"),
        "credits": dict_items("credit_level"),
        "statuses": dict_items("customer_status"),
        "v": vals,
    }


@bp.route("/customers")
@authlib.login_required
@authlib.perm_required("customer:view")
def index():
    wsql, args = _filter_params()
    total = query_one("SELECT COUNT(*) n FROM customers c" + wsql, args)["n"]
    page = get_page_args()
    pg = paginate(total, page)
    rows = query(
        "SELECT c.*, u.real_name AS owner_name FROM customers c "
        "LEFT JOIN users u ON c.owner_id = u.id" + wsql +
        " ORDER BY c.id DESC LIMIT ? OFFSET ?",
        args + [pg["per_page"], pg["offset"]])
    ctx = _form_values()
    return render_template("customers/list.html", customers=rows, pg=pg, f=request.args.to_dict(), **ctx)


@bp.route("/customers/new", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("customer:create")
def create():
    if request.method == "POST":
        v = request.form
        name = v.get("name", "").strip()
        if not name:
            flash("客户名称不能为空", "danger")
        else:
            now = now_str()
            me = authlib.current_user()
            owner_id = int(v.get("owner_id") or 0) or me["id"]
            if me["role_code"] == "sales":
                owner_id = me["id"]  # D13：销售只能把客户归属给自己
            cid = insert(
                "INSERT INTO customers (name, industry, level, source, region, address, phone, "
                "email, website, owner_id, status, credit_level, remark, created_by, created_at, updated_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (name, v.get("industry", "").strip(), v.get("level", "").strip(),
                 v.get("source", "").strip(), v.get("region", "").strip(),
                 v.get("address", "").strip(), v.get("phone", "").strip(),
                 v.get("email", "").strip(), v.get("website", "").strip(),
                 owner_id,
                 v.get("status", "正常").strip(), v.get("credit_level", "").strip(),
                 v.get("remark", "").strip(), me["id"], now, now))
            log_action("客户管理", "新增客户", "新增客户[%s]" % name)
            flash("客户新增成功", "success")
            return redirect(url_for("customers.detail", cid=cid))
    ctx = _form_values()
    ctx["v"]["owner_id"] = authlib.current_user()["id"]
    return render_template("customers/form.html", customer=None, title="新增客户", **ctx)


@bp.route("/customers/<int:cid>/edit", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("customer:edit")
def edit(cid):
    c = _get_or_404(cid)
    authlib.ensure_customer_owner(cid)  # D13：销售只能编辑自己负责的客户
    if request.method == "POST":
        v = request.form
        name = v.get("name", "").strip()
        if not name:
            flash("客户名称不能为空", "danger")
        else:
            owner_id = int(v.get("owner_id") or 0) or c["owner_id"]
            if authlib.current_user()["role_code"] == "sales":
                owner_id = c["owner_id"]  # D13：销售不可转移客户归属
            execute(
                "UPDATE customers SET name=?, industry=?, level=?, source=?, region=?, address=?, "
                "phone=?, email=?, website=?, owner_id=?, status=?, credit_level=?, remark=?, updated_at=? "
                "WHERE id=?",
                (name, v.get("industry", "").strip(), v.get("level", "").strip(),
                 v.get("source", "").strip(), v.get("region", "").strip(),
                 v.get("address", "").strip(), v.get("phone", "").strip(),
                 v.get("email", "").strip(), v.get("website", "").strip(),
                 owner_id,
                 v.get("status", "正常").strip(), v.get("credit_level", "").strip(),
                 v.get("remark", "").strip(), now_str(), cid))
            log_action("客户管理", "编辑客户", "编辑客户[%s]" % name)
            flash("客户信息已更新", "success")
            return redirect(url_for("customers.detail", cid=cid))
    ctx = _form_values(c)
    return render_template("customers/form.html", customer=c, title="编辑客户", **ctx)


@bp.route("/customers/<int:cid>/delete", methods=["POST"])
@authlib.login_required
@authlib.perm_required("customer:delete")
def delete(cid):
    c = _get_or_404(cid)
    execute("DELETE FROM customers WHERE id = ?", (cid,))
    log_action("客户管理", "删除客户", "删除客户[%s]（级联删除联系人/跟进/订单等关联数据）" % c["name"])
    flash("客户已删除（关联数据一并删除）", "success")
    return redirect(url_for("customers.index"))


@bp.route("/customers/<int:cid>")
@authlib.login_required
@authlib.perm_required("customer:view")
def detail(cid):
    c = _get_or_404(cid)
    authlib.ensure_customer_owner(cid)  # D13：销售只能查看自己负责的客户详情
    owner = query_one("SELECT id, real_name, username, phone FROM users WHERE id = ?", (c["owner_id"],))
    contacts = query("SELECT * FROM contacts WHERE customer_id = ? ORDER BY is_main DESC, id", (cid,))
    followups = query(
        "SELECT f.*, u.real_name AS user_name FROM followups f "
        "LEFT JOIN users u ON f.user_id = u.id WHERE f.customer_id = ? ORDER BY f.created_at DESC", (cid,))
    cares = query(
        "SELECT ca.*, u.real_name AS user_name FROM cares ca "
        "LEFT JOIN users u ON ca.user_id = u.id WHERE ca.customer_id = ? ORDER BY ca.care_date DESC", (cid,))
    opportunities = query("SELECT * FROM opportunities WHERE customer_id = ? ORDER BY id DESC", (cid,))
    orders = query("SELECT * FROM orders WHERE customer_id = ? ORDER BY id DESC", (cid,))
    services = query(
        "SELECT s.*, u.real_name AS assignee_name FROM services s "
        "LEFT JOIN users u ON s.assignee_id = u.id WHERE s.customer_id = ? ORDER BY s.id DESC", (cid,))
    transfers = query(
        "SELECT t.*, u1.real_name AS from_name, u2.real_name AS to_name FROM transfers t "
        "LEFT JOIN users u1 ON t.from_user_id = u1.id LEFT JOIN users u2 ON t.to_user_id = u2.id "
        "WHERE t.customer_id = ? ORDER BY t.created_at DESC", (cid,))
    loss_records = query("SELECT * FROM loss_records WHERE customer_id = ? ORDER BY created_at DESC", (cid,))
    users = query("SELECT id, real_name, username FROM users WHERE status=1 ORDER BY id")
    return render_template("customers/detail.html", c=c, owner=owner, contacts=contacts,
                           followups=followups, cares=cares, opportunities=opportunities,
                           orders=orders, services=services, transfers=transfers,
                           loss_records=loss_records, users=users, fmt_money=fmt_money)


@bp.route("/customers/<int:cid>/assign", methods=["POST"])
@authlib.login_required
@authlib.perm_required("customer:assign")
def assign(cid):
    c = _get_or_404(cid)
    try:
        owner_id = int(request.form.get("owner_id") or 0)
    except ValueError:
        owner_id = 0
    if not owner_id:
        flash("请选择负责人", "danger")
    else:
        execute("UPDATE customers SET owner_id = ?, updated_at = ? WHERE id = ?", (owner_id, now_str(), cid))
        log_action("客户管理", "分配负责人", "客户[%s] 负责人变更" % c["name"])
        flash("负责人已更新", "success")
    return redirect(url_for("customers.detail", cid=cid))


@bp.route("/customers/export")
@authlib.login_required
@authlib.perm_required("customer:export")
def export():
    wsql, args = _filter_params()
    rows = query(
        "SELECT c.*, u.real_name AS owner_name FROM customers c "
        "LEFT JOIN users u ON c.owner_id = u.id" + wsql + " ORDER BY c.id DESC", args)
    wb = Workbook()
    ws = wb.active
    ws.title = "客户列表"
    headers = ["ID", "客户名称", "行业", "客户等级", "来源", "地区", "地址", "电话", "邮箱",
               "网站", "负责人", "状态", "信用等级", "备注", "创建时间"]
    ws.append(headers)
    for r in rows:
        ws.append([r["id"], r["name"], r["industry"], r["level"], r["source"], r["region"],
                   r["address"], r["phone"], r["email"], r["website"], r["owner_name"] or "",
                   r["status"], r["credit_level"], r["remark"], r["created_at"]])
    for col, w in enumerate(["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O"], start=1):
        ws.column_dimensions[w].width = 14
    bio = io.BytesIO()
    wb.save(bio)
    bio.seek(0)
    log_action("客户管理", "导出客户", "导出客户列表 Excel 共 %d 条" % len(rows))
    return send_file(
        bio, as_attachment=True,
        download_name="客户列表_%s.xlsx" % today_str(),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
