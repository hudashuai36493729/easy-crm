# -*- coding: utf-8 -*-
"""仪表盘：统计卡片 + 图表数据 + 待办/预警列表（对齐参考项目首页）。"""
import datetime

from flask import Blueprint, redirect, render_template, url_for

from .. import auth as authlib
from ..db import query, query_one
from ..utils import today_str

bp = Blueprint("dashboard", __name__)


@bp.route("/")
def root():
    return redirect(url_for("dashboard.index"))


@bp.route("/dashboard")
@authlib.login_required
@authlib.perm_required("dashboard:view")
def index():
    u = authlib.current_user()
    now = datetime.datetime.now()
    month_start = now.replace(day=1).strftime("%Y-%m-%d %H:%M:%S")

    total_customers = query_one("SELECT COUNT(*) n FROM customers")["n"]
    month_new = query_one("SELECT COUNT(*) n FROM customers WHERE created_at >= ?", (month_start,))["n"]
    month_amount = query_one(
        "SELECT IFNULL(SUM(total_amount),0) s FROM orders "
        "WHERE created_at >= ? AND status != '已取消'", (month_start,))["s"]
    pending_services = query_one(
        "SELECT COUNT(*) n FROM services WHERE status='待处理'")["n"]
    warn_customers = query_one(
        "SELECT COUNT(*) n FROM customers WHERE status='流失预警'")["n"]
    total_orders = query_one("SELECT COUNT(*) n FROM orders")["n"]
    total_opportunities = query_one(
        "SELECT COUNT(*) n FROM opportunities WHERE status=1")["n"]

    # 近6个月订单金额趋势
    labels, values = [], []
    for i in range(5, -1, -1):
        m = now.month - i
        y = now.year + m // 12
        m = m % 12 + 1
        start = datetime.datetime(y, m, 1)
        end = (datetime.datetime(y, m + 1, 1) if m < 12 else datetime.datetime(y + 1, 1, 1))
        labels.append("%d-%02d" % (y, m))
        values.append(query_one(
            "SELECT IFNULL(SUM(total_amount),0) s FROM orders "
            "WHERE created_at >= ? AND created_at < ? AND status != '已取消'",
            (start.strftime("%Y-%m-%d %H:%M:%S"), end.strftime("%Y-%m-%d %H:%M:%S")))["s"])

    # 客户等级分布
    level_rows = query("SELECT level, COUNT(*) n FROM customers GROUP BY level ORDER BY n DESC")
    level_labels = [r["level"] for r in level_rows]
    level_values = [r["n"] for r in level_rows]

    # 待办：下次跟进时间在今天或之前（当前用户）
    my_todos = query(
        "SELECT f.*, c.name customer_name FROM followups f "
        "JOIN customers c ON f.customer_id = c.id "
        "WHERE f.user_id = ? AND f.next_time IS NOT NULL AND f.next_time <= ? "
        "ORDER BY f.next_time LIMIT 8",
        (u["id"], today_str() + " 23:59:59"))

    # 最近跟进
    recent_followups = query(
        "SELECT f.*, c.name customer_name, u.real_name user_name FROM followups f "
        "JOIN customers c ON f.customer_id = c.id "
        "LEFT JOIN users u ON f.user_id = u.id "
        "ORDER BY f.created_at DESC LIMIT 8")

    # 流失预警客户
    warn_list = query(
        "SELECT c.*, u.real_name owner_name FROM customers c "
        "LEFT JOIN users u ON c.owner_id = u.id WHERE c.status='流失预警' ORDER BY c.id LIMIT 5")

    return render_template(
        "dashboard.html",
        total_customers=total_customers, month_new=month_new,
        month_amount=month_amount, pending_services=pending_services,
        warn_customers=warn_customers, total_orders=total_orders,
        total_opportunities=total_opportunities,
        order_labels=labels, order_values=values,
        level_labels=level_labels, level_values=level_values,
        my_todos=my_todos, recent_followups=recent_followups, warn_list=warn_list,
    )
