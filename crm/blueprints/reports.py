# -*- coding: utf-8 -*-
"""报表域：统计报表中心。
顶部 4 个统计卡片 + 三个 Chart.js 图表（机会阶段分布 / 订单金额月度趋势 / 客户行业分布）。
图表 labels/values 全部由 Python 计算，模板用 tojson 注入，前端只负责 new Chart 渲染。"""
import datetime

from flask import Blueprint, render_template

from .. import auth as authlib
from ..db import query, query_one
from ..utils import dict_items, fmt_money

bp = Blueprint("reports", __name__)


@bp.route("/reports")
@authlib.login_required
@authlib.perm_required("report:view")
def index():
    # ---------- 顶部统计卡片 ----------
    total_customers = query_one("SELECT COUNT(*) n FROM customers")["n"]
    active_opportunities = query_one(
        "SELECT COUNT(*) n FROM opportunities WHERE status = 1")["n"]
    # 本月订单金额：order_date 前 7 位 = 当月（"YYYY-MM"）
    month = datetime.datetime.now().strftime("%Y-%m")
    month_amount = query_one(
        "SELECT IFNULL(SUM(total_amount), 0) s FROM orders "
        "WHERE substr(order_date, 1, 7) = ?", (month,))["s"]
    # 待处理服务：未分配处理人的工单（状态流转：待处理 -> 处理中 -> 已完成）
    pending_services = query_one(
        "SELECT COUNT(*) n FROM services "
        "WHERE status = '待处理'")["n"]

    # ---------- ① 机会阶段分布（柱状图）：按字典顺序补全缺失阶段为 0 ----------
    stage_rows = {r["stage"]: r["n"] for r in query(
        "SELECT stage, COUNT(*) n FROM opportunities GROUP BY stage")}
    stage_labels = [d["label"] for d in dict_items("opportunity_stage")]
    stage_values = [stage_rows.get(label, 0) for label in stage_labels]

    # ---------- ② 订单金额月度趋势（折线图）：group by substr(order_date,1,7)，取最近 12 个月 ----------
    month_rows = {r["m"]: r["s"] for r in query(
        "SELECT substr(order_date, 1, 7) AS m, IFNULL(SUM(total_amount), 0) AS s "
        "FROM orders GROUP BY m ORDER BY m")}
    now = datetime.datetime.now()
    ym = now.year * 12 + (now.month - 1)  # 当前月的绝对序号（以公元 0 年 1 月为 0）
    order_labels, order_values = [], []
    for i in range(11, -1, -1):
        t = ym - i
        label = "%d-%02d" % (t // 12, t % 12 + 1)
        order_labels.append(label)
        order_values.append(month_rows.get(label, 0))

    # ---------- ③ 客户行业分布（doughnut） ----------
    industry_rows = query(
        "SELECT industry, COUNT(*) n FROM customers "
        "WHERE industry != '' GROUP BY industry ORDER BY n DESC")
    industry_labels = [r["industry"] for r in industry_rows]
    industry_values = [r["n"] for r in industry_rows]

    return render_template(
        "reports/reports.html",
        total_customers=total_customers,
        active_opportunities=active_opportunities,
        month_amount=month_amount,
        pending_services=pending_services,
        stage_labels=stage_labels, stage_values=stage_values,
        order_labels=order_labels, order_values=order_values,
        industry_labels=industry_labels, industry_values=industry_values,
        fmt_money=fmt_money,
    )
