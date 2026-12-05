# -*- coding: utf-8 -*-
"""服务域：客户服务管理（列表 / 新增 / 详情 / 分配处理人 / 处理完成 / 删除）。
状态流转（自定义字符串，不入字典）：待处理 -> 处理中 -> 已完成。
- 端点命名（客户详情页已引用，不能改）：
  service_create（/services/new）、service_detail（GET /services/<int:sid>）
- 权限码：service:view / service:create / service:edit / service:assign /
  service:handle（处理完成）/ service:delete
"""
from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   url_for)

from .. import auth as authlib
from ..db import execute, insert, query, query_one
from ..utils import dict_items, get_page_args, log_action, now_str, paginate

bp = Blueprint("service", __name__)

# 服务状态流转（与种子数据、仪表盘/报表统计口径一致）
SERVICE_STATUSES = ["待处理", "处理中", "已完成"]


def _to_int(s, default=0):
    try:
        return int(s)
    except (TypeError, ValueError):
        return default


def _svc_or_404(sid):
    s = query_one("SELECT * FROM services WHERE id = ?", (sid,))
    if not s:
        abort(404)
    return s


@bp.route("/services")
@authlib.login_required
@authlib.perm_required("service:view")
def services():
    """服务列表：客户关键词 / 类型 / 状态 / 处理人筛选。"""
    kw = request.args.get("keyword", "").strip()
    stype = request.args.get("type", "").strip()
    status = request.args.get("status", "").strip()
    assignee = request.args.get("assignee_id", "").strip()
    where, args = [], []
    if kw:
        where.append("(c.name LIKE ? OR s.title LIKE ?)")
        args += ["%%%s%%" % kw] * 2
    if stype:
        where.append("s.type = ?")
        args.append(stype)
    if status:
        where.append("s.status = ?")
        args.append(status)
    if assignee:
        where.append("s.assignee_id = ?")
        args.append(_to_int(assignee))
    scope_sql, scope_args = authlib.data_scope()
    if scope_sql:
        where.append(scope_sql)
        args += scope_args
    wsql = (" WHERE " + " AND ".join(where)) if where else ""
    total = query_one(
        "SELECT COUNT(*) n FROM services s JOIN customers c ON s.customer_id = c.id"
        + wsql, args)["n"]
    page = get_page_args()
    pg = paginate(total, page)
    rows = query(
        "SELECT s.*, c.name AS customer_name, u.real_name AS assignee_name "
        "FROM services s JOIN customers c ON s.customer_id = c.id "
        "LEFT JOIN users u ON s.assignee_id = u.id" + wsql +
        " ORDER BY s.id DESC LIMIT ? OFFSET ?",
        args + [pg["per_page"], pg["offset"]])
    users = query("SELECT id, real_name, username FROM users WHERE status=1 ORDER BY id")
    return render_template("service/services_list.html", services=rows, pg=pg,
                           f=request.args.to_dict(), users=users,
                           types=dict_items("service_type"),
                           statuses=SERVICE_STATUSES)


@bp.route("/services/new", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("service:create")
def service_create():
    """新增服务：支持 ?customer_id= 预选，保存后跳回客户详情。状态默认"待处理"。
    D13：sales 只能给自己负责的客户建服务。"""
    scope_sql, scope_args = authlib.data_scope()
    if scope_sql:
        customers = query("SELECT c.id, c.name FROM customers c WHERE " + scope_sql +
                          " ORDER BY c.id DESC", scope_args)
    else:
        customers = query("SELECT id, name FROM customers ORDER BY id DESC")
    v = {"customer_id": _to_int(request.args.get("customer_id"), 0),
         "title": "", "type": "咨询", "content": ""}
    if request.method == "POST":
        f = request.form
        customer_id = _to_int(f.get("customer_id"), 0)
        title = f.get("title", "").strip()
        content = f.get("content", "").strip()
        stype = f.get("type", "").strip()
        v = {"customer_id": customer_id, "title": title, "type": stype,
             "content": content}
        if not customer_id or not query_one("SELECT id FROM customers WHERE id = ?",
                                            (customer_id,)):
            flash("请选择有效客户", "danger")
        elif not title:
            flash("服务主题不能为空", "danger")
        elif not content:
            flash("服务内容不能为空", "danger")
        else:
            authlib.ensure_customer_owner(customer_id)  # D13
            now = now_str()
            sid = insert(
                "INSERT INTO services (customer_id, title, type, content, status, "
                "assignee_id, handler_result, feedback, created_by, created_at, updated_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (customer_id, title, stype, content, "待处理", None, "", "",
                 authlib.current_user()["id"], now, now))
            log_action("服务管理", "新增服务", "新增服务[%s]" % title)
            flash("服务记录新增成功", "success")
            cid = _to_int(request.args.get("customer_id"), 0) or customer_id
            if cid:
                return redirect(url_for("customers.detail", cid=cid))
            return redirect(url_for("service.services"))
    return render_template("service/service_form.html", title="新增服务",
                           customers=customers, types=dict_items("service_type"), v=v)


@bp.route("/services/<int:sid>")
@authlib.login_required
@authlib.perm_required("service:view")
def service_detail(sid):
    """服务详情：详情卡片 + 分配处理人表单 + 处理完成表单（路径参数名 sid）。"""
    s = query_one(
        "SELECT s.*, c.name AS customer_name, c.phone AS customer_phone, "
        "u1.real_name AS assignee_name, u2.real_name AS creator_name "
        "FROM services s JOIN customers c ON s.customer_id = c.id "
        "LEFT JOIN users u1 ON s.assignee_id = u1.id "
        "LEFT JOIN users u2 ON s.created_by = u2.id WHERE s.id = ?", (sid,))
    if not s:
        abort(404)
    authlib.ensure_customer_owner(s["customer_id"])  # D13
    users = query("SELECT id, real_name, username FROM users WHERE status=1 ORDER BY id")
    return render_template("service/service_detail.html", s=s, users=users)


@bp.route("/services/<int:sid>/assign", methods=["POST"])
@authlib.login_required
@authlib.perm_required("service:assign")
def service_assign(sid):
    """分配处理人：更新 assignee_id 并把状态改为"处理中"。"""
    s = _svc_or_404(sid)
    assignee_id = _to_int(request.form.get("assignee_id"), 0)
    if not assignee_id or not query_one("SELECT id FROM users WHERE id = ? AND status = 1",
                                        (assignee_id,)):
        flash("请选择有效的处理人", "danger")
    else:
        execute("UPDATE services SET assignee_id = ?, status = '处理中', updated_at = ? "
                "WHERE id = ?", (assignee_id, now_str(), sid))
        u = query_one("SELECT real_name FROM users WHERE id = ?", (assignee_id,))
        log_action("服务管理", "分配服务",
                   "服务[%s] 分配给 %s，状态更新为处理中" % (s["title"], u["real_name"] or ""))
        flash("已分配处理人，状态更新为处理中", "success")
    return redirect(url_for("service.service_detail", sid=sid))


@bp.route("/services/<int:sid>/finish", methods=["POST"])
@authlib.login_required
@authlib.perm_required("service:handle")
def service_finish(sid):
    """处理完成：写处理结果 + 客户反馈，状态改为"已完成"。"""
    s = _svc_or_404(sid)
    result = request.form.get("handler_result", "").strip()
    feedback = request.form.get("feedback", "").strip()
    if not result:
        flash("处理结果不能为空", "danger")
    else:
        execute("UPDATE services SET handler_result = ?, feedback = ?, status = '已完成', "
                "updated_at = ? WHERE id = ?", (result, feedback, now_str(), sid))
        log_action("服务管理", "处理完成", "服务[%s] 处理完成" % s["title"])
        flash("服务已完成", "success")
    return redirect(url_for("service.service_detail", sid=sid))


@bp.route("/services/<int:sid>/delete", methods=["POST"])
@authlib.login_required
@authlib.perm_required("service:delete")
def service_delete(sid):
    s = _svc_or_404(sid)
    execute("DELETE FROM services WHERE id = ?", (sid,))
    log_action("服务管理", "删除服务", "删除服务[%s]" % s["title"])
    flash("服务记录已删除", "success")
    return redirect(url_for("service.services"))
