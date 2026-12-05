# -*- coding: utf-8 -*-
"""销售域：销售机会 / 订单 / 产品 / 产品分类。
约定（对齐 customers 黄金样板）：
- 装饰器顺序：@bp.route -> @authlib.login_required -> @authlib.perm_required("码")
- 写操作：log_action + flash + redirect
- 列表页：data-search-form 搜索表单 + paginate + _pagination.html
- 表单页：新增 GET/POST /xxx/new（支持 ?customer_id= 预选，保存后跳客户详情），
  编辑 GET/POST /xxx/<id>/edit
- 端点命名（客户详情页已引用，不能改）：
  opportunity_create（/opportunities/new）、order_create（/orders/new）、
  order_detail（GET /orders/<int:oid>）
- 订单明细：前端动态行，字段名 product_id[] / quantity[]，
  后端 request.form.getlist 取值并按数据库价格重算金额，同一事务插入 orders + order_items。
"""
from flask import (Blueprint, abort, flash, redirect, render_template, request,
                   url_for)

from .. import auth as authlib
from ..db import execute, get_db, insert, query, query_one
from ..utils import (dict_items, fmt_money, gen_order_no, get_page_args,
                     log_action, now_str, paginate, today_str)

bp = Blueprint("sales", __name__)


# ================================================================ 小工具
def _to_int(s, default=0):
    """安全转 int，失败返回默认值。"""
    try:
        return int(s)
    except (TypeError, ValueError):
        return default


def _to_float(s, default=0.0):
    """安全转 float，失败返回默认值。"""
    try:
        return float(s)
    except (TypeError, ValueError):
        return default


def _opp_or_404(oid):
    o = query_one("SELECT * FROM opportunities WHERE id = ?", (oid,))
    if not o:
        abort(404)
    return o


def _order_or_404(oid):
    o = query_one("SELECT * FROM orders WHERE id = ?", (oid,))
    if not o:
        abort(404)
    return o


def _product_or_404(pid):
    p = query_one("SELECT * FROM products WHERE id = ?", (pid,))
    if not p:
        abort(404)
    return p


# ================================================================ A. 销售机会
@bp.route("/opportunities")
@authlib.login_required
@authlib.perm_required("opportunity:view")
def opportunities():
    """机会列表：客户关键词 / 阶段 / 状态筛选。"""
    kw = request.args.get("keyword", "").strip()
    stage = request.args.get("stage", "").strip()
    status = request.args.get("status", "").strip()
    where, args = [], []
    if kw:
        where.append("c.name LIKE ?")
        args.append("%%%s%%" % kw)
    if stage:
        where.append("o.stage = ?")
        args.append(stage)
    if status in ("0", "1"):
        where.append("o.status = ?")
        args.append(int(status))
    scope_sql, scope_args = authlib.data_scope()
    if scope_sql:
        where.append(scope_sql)
        args += scope_args
    wsql = (" WHERE " + " AND ".join(where)) if where else ""
    total = query_one(
        "SELECT COUNT(*) n FROM opportunities o JOIN customers c ON o.customer_id = c.id"
        + wsql, args)["n"]
    page = get_page_args()
    pg = paginate(total, page)
    rows = query(
        "SELECT o.*, c.name AS customer_name, u.real_name AS owner_name "
        "FROM opportunities o JOIN customers c ON o.customer_id = c.id "
        "LEFT JOIN users u ON o.user_id = u.id" + wsql +
        " ORDER BY o.id DESC LIMIT ? OFFSET ?",
        args + [pg["per_page"], pg["offset"]])
    return render_template("sales/opportunities_list.html", opportunities=rows,
                           pg=pg, f=request.args.to_dict(),
                           stages=dict_items("opportunity_stage"),
                           fmt_money=fmt_money)


def _opp_form_values(o=None):
    """机会表单下拉数据 + 提交值解析，新增/编辑共用。D13：sales 只能选自己负责的客户。"""
    users = query("SELECT id, real_name, username FROM users WHERE status=1 ORDER BY id")
    scope_sql, scope_args = authlib.data_scope()
    if scope_sql:
        customers = query("SELECT c.id, c.name FROM customers c WHERE " + scope_sql +
                          " ORDER BY c.id DESC", scope_args)
    else:
        customers = query("SELECT id, name FROM customers ORDER BY id DESC")
    v = {"customer_id": 0, "name": "", "amount": "", "stage": "初步接洽",
         "probability": 20, "expected_date": "", "user_id": 0, "status": 1,
         "description": ""}
    if request.method == "POST":
        # 校验失败回显
        v = {"customer_id": _to_int(request.form.get("customer_id"), 0),
             "name": request.form.get("name", "").strip(),
             "amount": request.form.get("amount", "").strip(),
             "stage": request.form.get("stage", "初步接洽").strip(),
             "probability": request.form.get("probability", "").strip(),
             "expected_date": request.form.get("expected_date", "").strip(),
             "user_id": _to_int(request.form.get("user_id"), 0),
             "status": _to_int(request.form.get("status"), 1),
             "description": request.form.get("description", "").strip()}
    elif o:
        v = {k: (o[k] if o[k] is not None else "") for k in v}
        # 种子数据 expected_date 是完整时间串，date 输入框只接受 YYYY-MM-DD
        v["expected_date"] = (v["expected_date"] or "")[:10]
        v["customer_id"] = _to_int(v["customer_id"], 0)
        v["user_id"] = _to_int(v["user_id"], 0)
    return {"users": users, "customers": customers,
            "stages": dict_items("opportunity_stage"), "v": v}


@bp.route("/opportunities/new", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("opportunity:create")
def opportunity_create():
    """新增机会：支持 ?customer_id= 预选，保存后跳回客户详情。"""
    if request.method == "POST":
        f = request.form
        name = f.get("name", "").strip()
        customer_id = _to_int(f.get("customer_id"), 0)
        if not name:
            flash("机会名称不能为空", "danger")
        elif not customer_id or not query_one("SELECT id FROM customers WHERE id = ?",
                                              (customer_id,)):
            flash("请选择有效客户", "danger")
        else:
            authlib.ensure_customer_owner(customer_id)  # D13
            amount = _to_float(f.get("amount"), 0.0)
            probability = max(0, min(100, _to_int(f.get("probability"), 20)))
            user_id = _to_int(f.get("user_id"), 0) or authlib.current_user()["id"]
            insert(
                "INSERT INTO opportunities (customer_id, name, amount, stage, probability, "
                "expected_date, user_id, status, description, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (customer_id, name, amount, f.get("stage", "初步接洽").strip(),
                 probability, f.get("expected_date", "").strip() or None, user_id,
                 _to_int(f.get("status"), 1), f.get("description", "").strip(), now_str()))
            log_action("销售管理", "新增销售机会", "新增销售机会[%s]" % name)
            flash("销售机会新增成功", "success")
            cid = _to_int(request.args.get("customer_id"), 0) or customer_id
            if cid:
                return redirect(url_for("customers.detail", cid=cid))
            return redirect(url_for("sales.opportunities"))
    ctx = _opp_form_values()
    if request.method != "POST":
        # 仅首次打开时预选客户与当前用户，校验失败时保留表单已提交值
        ctx["v"]["customer_id"] = _to_int(request.args.get("customer_id"), 0)
        ctx["v"]["user_id"] = authlib.current_user()["id"]
    return render_template("sales/opportunity_form.html", opportunity=None,
                           title="新增销售机会", **ctx)


@bp.route("/opportunities/<int:oid>/edit", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("opportunity:edit")
def opportunity_edit(oid):
    o = _opp_or_404(oid)
    authlib.ensure_customer_owner(o["customer_id"])  # D13
    if request.method == "POST":
        f = request.form
        name = f.get("name", "").strip()
        customer_id = _to_int(f.get("customer_id"), 0)
        if not name:
            flash("机会名称不能为空", "danger")
        elif not customer_id or not query_one("SELECT id FROM customers WHERE id = ?",
                                              (customer_id,)):
            flash("请选择有效客户", "danger")
        else:
            authlib.ensure_customer_owner(customer_id)  # D13：不可转移到他人负责的客户
            amount = _to_float(f.get("amount"), 0.0)
            probability = max(0, min(100, _to_int(f.get("probability"), 20)))
            user_id = _to_int(f.get("user_id"), 0) or o["user_id"]
            execute(
                "UPDATE opportunities SET customer_id=?, name=?, amount=?, stage=?, "
                "probability=?, expected_date=?, user_id=?, status=?, description=? WHERE id=?",
                (customer_id, name, amount, f.get("stage", "初步接洽").strip(),
                 probability, f.get("expected_date", "").strip() or None, user_id,
                 _to_int(f.get("status"), 1), f.get("description", "").strip(), oid))
            log_action("销售管理", "编辑销售机会", "编辑销售机会[%s]" % name)
            flash("销售机会已更新", "success")
            return redirect(url_for("sales.opportunities"))
    ctx = _opp_form_values(o)
    return render_template("sales/opportunity_form.html", opportunity=o,
                           title="编辑销售机会", **ctx)


@bp.route("/opportunities/<int:oid>/close", methods=["POST"])
@authlib.login_required
@authlib.perm_required("opportunity:edit")
def opportunity_close(oid):
    """关闭机会：状态置 0 并写日志（无需跟进记录）。"""
    o = _opp_or_404(oid)
    authlib.ensure_customer_owner(o["customer_id"])  # D13
    if o["status"] != 1:
        flash("该机会已处于关闭状态", "info")
    else:
        execute("UPDATE opportunities SET status = 0 WHERE id = ?", (oid,))
        log_action("销售管理", "关闭销售机会", "关闭销售机会[%s]" % o["name"])
        flash("销售机会已关闭", "success")
    return redirect(url_for("sales.opportunities"))


@bp.route("/opportunities/<int:oid>/delete", methods=["POST"])
@authlib.login_required
@authlib.perm_required("opportunity:delete")
def opportunity_delete(oid):
    o = _opp_or_404(oid)
    execute("DELETE FROM opportunities WHERE id = ?", (oid,))
    log_action("销售管理", "删除销售机会", "删除销售机会[%s]" % o["name"])
    flash("销售机会已删除", "success")
    return redirect(url_for("sales.opportunities"))


# ================================================================ B. 订单管理
@bp.route("/orders")
@authlib.login_required
@authlib.perm_required("order:view")
def orders():
    """订单列表：订单号/客户关键词、状态、起止日期筛选。"""
    kw = request.args.get("keyword", "").strip()
    status = request.args.get("status", "").strip()
    start = request.args.get("start_date", "").strip()
    end = request.args.get("end_date", "").strip()
    where, args = [], []
    if kw:
        where.append("(o.order_no LIKE ? OR c.name LIKE ?)")
        args += ["%%%s%%" % kw] * 2
    if status:
        where.append("o.status = ?")
        args.append(status)
    if start:
        where.append("o.order_date >= ?")
        args.append(start)
    if end:
        where.append("o.order_date <= ?")
        args.append(end)
    scope_sql, scope_args = authlib.data_scope()
    if scope_sql:
        where.append(scope_sql)
        args += scope_args
    wsql = (" WHERE " + " AND ".join(where)) if where else ""
    total = query_one(
        "SELECT COUNT(*) n FROM orders o JOIN customers c ON o.customer_id = c.id"
        + wsql, args)["n"]
    page = get_page_args()
    pg = paginate(total, page)
    rows = query(
        "SELECT o.*, c.name AS customer_name, u.real_name AS user_name "
        "FROM orders o JOIN customers c ON o.customer_id = c.id "
        "LEFT JOIN users u ON o.user_id = u.id" + wsql +
        " ORDER BY o.id DESC LIMIT ? OFFSET ?",
        args + [pg["per_page"], pg["offset"]])
    return render_template("sales/orders_list.html", orders=rows, pg=pg,
                           f=request.args.to_dict(),
                           statuses=dict_items("order_status"),
                           fmt_money=fmt_money)


@bp.route("/orders/new", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("order:create")
def order_create():
    """新增订单：动态明细行（product_id[]/quantity[]），后端重算金额，同一事务落库。
    D13：sales 的客户与机会下拉只含自己负责客户的数据。"""
    scope_sql, scope_args = authlib.data_scope()
    if scope_sql:
        customers = query("SELECT c.id, c.name FROM customers c WHERE " + scope_sql +
                          " ORDER BY c.id DESC", scope_args)
        opps = query(
            "SELECT o.id, o.name, o.customer_id, c.name AS customer_name "
            "FROM opportunities o JOIN customers c ON o.customer_id = c.id "
            "WHERE o.status = 1 AND " + scope_sql + " ORDER BY o.id DESC", scope_args)
    else:
        customers = query("SELECT id, name FROM customers ORDER BY id DESC")
        opps = query(
            "SELECT o.id, o.name, o.customer_id, c.name AS customer_name "
            "FROM opportunities o JOIN customers c ON o.customer_id = c.id "
            "WHERE o.status = 1 ORDER BY o.id DESC")
    products = query("SELECT id, name, model, unit, price, stock FROM products ORDER BY id")
    v = {"customer_id": _to_int(request.args.get("customer_id"), 0),
         "opportunity_id": 0, "order_date": today_str(), "status": "待审核",
         "remark": ""}
    rows = [{"product_id": 0, "quantity": 1}]  # 保证表单始终有一行明细
    if request.method == "POST":
        f = request.form
        customer_id = _to_int(f.get("customer_id"), 0)
        opportunity_id = _to_int(f.get("opportunity_id"), 0) or None
        order_date = f.get("order_date", "").strip() or today_str()
        status = f.get("status", "待审核").strip()
        remark = f.get("remark", "").strip()
        # 明细行解析：product_id[] 与 quantity[] 一一配对
        items = []
        for pid, qt in zip(f.getlist("product_id[]"), f.getlist("quantity[]")):
            pid_i = _to_int(pid, 0)
            qt_i = _to_int(qt, 0)
            if pid_i and qt_i > 0:
                items.append([pid_i, qt_i])
        v = {"customer_id": customer_id, "opportunity_id": opportunity_id or 0,
             "order_date": order_date, "status": status, "remark": remark}
        rows = ([{"product_id": p, "quantity": q} for p, q in items]
                or [{"product_id": 0, "quantity": 1}])
        if not customer_id or not query_one("SELECT id FROM customers WHERE id = ?",
                                            (customer_id,)):
            flash("请选择有效客户", "danger")
        elif not items:
            flash("请至少添加一行有效的订单明细（产品与数量均不能为空）", "danger")
        else:
            authlib.ensure_customer_owner(customer_id)  # D13
            # 按数据库价格重算金额（不信任前端提交的价格）
            placeholders = ",".join("?" * len(items))
            prows = query("SELECT id, name, price FROM products WHERE id IN (%s)" % placeholders,
                          [p for p, _ in items])
            pmap = {p["id"]: p for p in prows}
            total = 0.0
            valid = []
            for pid, qt in items:
                p = pmap.get(pid)
                if not p:
                    continue
                valid.append((p, qt))
                total += p["price"] * qt
            if not valid:
                flash("所选产品不存在或已删除", "danger")
            else:
                order_no = gen_order_no()
                total = round(total, 2)
                # 同一事务插入 orders + order_items
                db = get_db()
                cur = db.execute(
                    "INSERT INTO orders (order_no, customer_id, opportunity_id, user_id, "
                    "total_amount, status, order_date, remark, created_at) "
                    "VALUES (?,?,?,?,?,?,?,?,?)",
                    (order_no, customer_id, opportunity_id,
                     authlib.current_user()["id"], total, status, order_date, remark,
                     now_str()))
                oid = cur.lastrowid
                for p, qt in valid:
                    db.execute(
                        "INSERT INTO order_items (order_id, product_id, product_name, price, "
                        "quantity, subtotal) VALUES (?,?,?,?,?,?)",
                        (oid, p["id"], p["name"], p["price"], qt,
                         round(p["price"] * qt, 2)))
                db.commit()
                cname = query_one("SELECT name FROM customers WHERE id = ?",
                                  (customer_id,))["name"]
                log_action("销售管理", "新增订单",
                           "新增订单[%s] 客户[%s] 金额 ¥%s" % (order_no, cname,
                                                              fmt_money(total)))
                flash("订单新增成功，共 %d 项明细" % len(valid), "success")
                cid = _to_int(request.args.get("customer_id"), 0) or customer_id
                if cid:
                    return redirect(url_for("customers.detail", cid=cid))
                return redirect(url_for("sales.orders"))
    return render_template("sales/order_form.html", title="新增订单",
                           customers=customers, products=products,
                           opportunities=opps, statuses=dict_items("order_status"),
                           v=v, rows=rows, fmt_money=fmt_money)


@bp.route("/orders/<int:oid>")
@authlib.login_required
@authlib.perm_required("order:view")
def order_detail(oid):
    """订单详情：订单头信息 + 明细表格 + 金额合计（路径参数名 oid，客户详情页已引用）。"""
    o = query_one(
        "SELECT od.*, c.name AS customer_name, u.real_name AS user_name, "
        "op.name AS opportunity_name FROM orders od "
        "JOIN customers c ON od.customer_id = c.id "
        "LEFT JOIN users u ON od.user_id = u.id "
        "LEFT JOIN opportunities op ON od.opportunity_id = op.id WHERE od.id = ?",
        (oid,))
    if not o:
        abort(404)
    authlib.ensure_customer_owner(o["customer_id"])  # D13
    items = query("SELECT * FROM order_items WHERE order_id = ? ORDER BY id", (oid,))
    return render_template("sales/order_detail.html", order=o, items=items,
                           fmt_money=fmt_money)


@bp.route("/orders/<int:oid>/delete", methods=["POST"])
@authlib.login_required
@authlib.perm_required("order:delete")
def order_delete(oid):
    """删除订单：order_items 由外键 ON DELETE CASCADE 级联删除。"""
    o = _order_or_404(oid)
    execute("DELETE FROM orders WHERE id = ?", (oid,))
    log_action("销售管理", "删除订单", "删除订单[%s]（明细级联删除）" % o["order_no"])
    flash("订单已删除（明细一并删除）", "success")
    return redirect(url_for("sales.orders"))


# ================================================================ C. 产品管理
@bp.route("/products")
@authlib.login_required
@authlib.perm_required("product:view")
def products():
    """产品列表：名称/型号关键词 + 分类筛选。"""
    kw = request.args.get("keyword", "").strip()
    cat = request.args.get("category_id", "").strip()
    where, args = [], []
    if kw:
        where.append("(p.name LIKE ? OR p.model LIKE ?)")
        args += ["%%%s%%" % kw] * 2
    if cat:
        where.append("p.category_id = ?")
        args.append(_to_int(cat))
    wsql = (" WHERE " + " AND ".join(where)) if where else ""
    total = query_one("SELECT COUNT(*) n FROM products p" + wsql, args)["n"]
    page = get_page_args()
    pg = paginate(total, page)
    rows = query(
        "SELECT p.*, c.name AS category_name FROM products p "
        "LEFT JOIN categories c ON p.category_id = c.id" + wsql +
        " ORDER BY p.id DESC LIMIT ? OFFSET ?",
        args + [pg["per_page"], pg["offset"]])
    cats = query("SELECT id, name FROM categories ORDER BY id")
    return render_template("sales/products_list.html", products=rows, pg=pg,
                           categories=cats, f=request.args.to_dict(),
                           fmt_money=fmt_money)


def _product_form_values(p=None):
    cats = query("SELECT id, name FROM categories ORDER BY id")
    v = {"category_id": 0, "name": "", "model": "", "unit": "件",
         "price": "", "stock": 0, "remark": ""}
    if request.method == "POST":
        v = {"category_id": _to_int(request.form.get("category_id"), 0),
             "name": request.form.get("name", "").strip(),
             "model": request.form.get("model", "").strip(),
             "unit": request.form.get("unit", "件").strip(),
             "price": request.form.get("price", "").strip(),
             "stock": request.form.get("stock", "").strip(),
             "remark": request.form.get("remark", "").strip()}
    elif p:
        v = {k: (p[k] if p[k] is not None else "") for k in v}
        v["category_id"] = _to_int(v["category_id"], 0)
    return {"cats": cats, "v": v}


@bp.route("/products/new", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("product:create")
def product_create():
    if request.method == "POST":
        f = request.form
        name = f.get("name", "").strip()
        if not name:
            flash("产品名称不能为空", "danger")
        else:
            insert(
                "INSERT INTO products (category_id, name, model, unit, price, stock, "
                "remark, created_at) VALUES (?,?,?,?,?,?,?,?)",
                (_to_int(f.get("category_id"), 0) or None, name,
                 f.get("model", "").strip(), f.get("unit", "件").strip() or "件",
                 _to_float(f.get("price"), 0.0), _to_int(f.get("stock"), 0),
                 f.get("remark", "").strip(), now_str()))
            log_action("销售管理", "新增产品", "新增产品[%s]" % name)
            flash("产品新增成功", "success")
            return redirect(url_for("sales.products"))
    ctx = _product_form_values()
    return render_template("sales/product_form.html", product=None,
                           title="新增产品", **ctx)


@bp.route("/products/<int:pid>/edit", methods=["GET", "POST"])
@authlib.login_required
@authlib.perm_required("product:edit")
def product_edit(pid):
    p = _product_or_404(pid)
    if request.method == "POST":
        f = request.form
        name = f.get("name", "").strip()
        if not name:
            flash("产品名称不能为空", "danger")
        else:
            execute(
                "UPDATE products SET category_id=?, name=?, model=?, unit=?, price=?, "
                "stock=?, remark=? WHERE id=?",
                (_to_int(f.get("category_id"), 0) or None, name,
                 f.get("model", "").strip(), f.get("unit", "件").strip() or "件",
                 _to_float(f.get("price"), 0.0), _to_int(f.get("stock"), 0),
                 f.get("remark", "").strip(), pid))
            log_action("销售管理", "编辑产品", "编辑产品[%s]" % name)
            flash("产品已更新", "success")
            return redirect(url_for("sales.products"))
    ctx = _product_form_values(p)
    return render_template("sales/product_form.html", product=p,
                           title="编辑产品", **ctx)


@bp.route("/products/<int:pid>/delete", methods=["POST"])
@authlib.login_required
@authlib.perm_required("product:delete")
def product_delete(pid):
    p = _product_or_404(pid)
    used = query_one("SELECT COUNT(*) n FROM order_items WHERE product_id = ?", (pid,))["n"]
    if used:
        flash("产品[%s]已被 %d 条订单明细引用，不能删除" % (p["name"], used), "danger")
    else:
        execute("DELETE FROM products WHERE id = ?", (pid,))
        log_action("销售管理", "删除产品", "删除产品[%s]" % p["name"])
        flash("产品已删除", "success")
    return redirect(url_for("sales.products"))


# ---------------- 产品分类
@bp.route("/products/categories")
@authlib.login_required
@authlib.perm_required("product:view")
def categories():
    """分类列表：名称 + 产品数，内嵌新增表单。"""
    rows = query(
        "SELECT c.*, COUNT(p.id) AS product_count FROM categories c "
        "LEFT JOIN products p ON p.category_id = c.id GROUP BY c.id ORDER BY c.id")
    return render_template("sales/categories_list.html", categories=rows)


@bp.route("/products/categories/create", methods=["POST"])
@authlib.login_required
@authlib.perm_required("product:create")
def category_create():
    name = request.form.get("name", "").strip()
    if not name:
        flash("分类名称不能为空", "danger")
    else:
        insert("INSERT INTO categories (name, remark) VALUES (?,?)",
               (name, request.form.get("remark", "").strip()))
        log_action("销售管理", "新增产品分类", "新增产品分类[%s]" % name)
        flash("分类新增成功", "success")
    return redirect(url_for("sales.categories"))


@bp.route("/products/categories/<int:cid>/delete", methods=["POST"])
@authlib.login_required
@authlib.perm_required("product:delete")
def category_delete(cid):
    c = query_one("SELECT * FROM categories WHERE id = ?", (cid,))
    if not c:
        abort(404)
    cnt = query_one("SELECT COUNT(*) n FROM products WHERE category_id = ?", (cid,))["n"]
    if cnt:
        flash("分类[%s]下还有 %d 个产品，不能删除" % (c["name"], cnt), "danger")
    else:
        execute("DELETE FROM categories WHERE id = ?", (cid,))
        log_action("销售管理", "删除产品分类", "删除产品分类[%s]" % c["name"])
        flash("分类已删除", "success")
    return redirect(url_for("sales.categories"))
