# -*- coding: utf-8 -*-
"""通用工具：时间、分页、金额、字典读取、操作日志、订单号、流失自动检测。"""
import datetime
import math
import random

from flask import request, session

from . import config
from .db import get_conn, insert, query, query_one


def now_str():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today_str():
    return datetime.date.today().strftime("%Y-%m-%d")


def days_ago_str(n):
    return (datetime.datetime.now() - datetime.timedelta(days=n)).strftime("%Y-%m-%d %H:%M:%S")


def fmt_money(v):
    try:
        v = float(v or 0)
    except (TypeError, ValueError):
        v = 0.0
    return "{:,.2f}".format(v)


def parse_dt(s):
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(s, fmt)
        except (TypeError, ValueError):
            continue
    return None


def get_page_args(default_page=1):
    try:
        page = int(request.args.get("page", default_page))
    except (TypeError, ValueError):
        page = default_page
    return max(1, page)


def paginate(total, page, per_page=None):
    per_page = per_page or config.PAGE_SIZE
    pages = max(1, math.ceil(total / per_page)) if total else 1
    page = max(1, min(page, pages))
    return {
        "page": page, "pages": pages, "total": total, "per_page": per_page,
        "offset": (page - 1) * per_page,
        "has_prev": page > 1, "has_next": page < pages,
    }


def dict_items(type_code, enabled_only=True):
    """按字典类型 code 读取条目列表。"""
    extra = "AND i.enabled=1" if enabled_only else ""
    return query(
        "SELECT i.* FROM dict_items i JOIN dict_types t ON i.type_id = t.id "
        "WHERE t.code = ? %s ORDER BY i.sort, i.id" % extra,
        (type_code,),
    )


def log_action(module, action, detail=""):
    """写操作日志（决策：对齐参考项目 AOP 日志，采用显式调用方式）。"""
    try:
        uid = session.get("uid")
        username = "-"
        if uid:
            u = query_one("SELECT username FROM users WHERE id = ?", (uid,))
            username = u["username"] if u else "-"
        insert(
            "INSERT INTO operation_logs (user_id, username, module, action, detail, ip, created_at) "
            "VALUES (?,?,?,?,?,?,?)",
            (uid, username, module, action, detail or "", request.remote_addr or "", now_str()),
        )
    except Exception:
        pass


def gen_order_no():
    """订单号：SO+年月日时分秒+两位随机数（参考项目订单由外接系统产生，此处自研生成）。"""
    return "SO" + datetime.datetime.now().strftime("%Y%m%d%H%M%S") + "%02d" % random.randint(10, 99)


def run_loss_check():
    """客户流失自动检测（决策 D11）：
    距最近一次跟进 > LOSS_AUTO_DAYS -> 已流失；> LOSS_WARN_DAYS -> 流失预警。
    无跟进记录时以客户创建时间为基准。返回本次变化的记录数。
    """
    conn = get_conn()
    changed = 0
    try:
        now = datetime.datetime.now()
        rows = conn.execute(
            "SELECT id, name, status, created_at FROM customers "
            "WHERE status IN ('正常','流失预警','暂缓流失')"
        ).fetchall()
        for r in rows:
            last_row = conn.execute(
                "SELECT MAX(created_at) AS m FROM followups WHERE customer_id = ?", (r["id"],)
            ).fetchone()
            ref = (last_row["m"] or r["created_at"]) if last_row else r["created_at"]
            ref_dt = parse_dt(ref)
            if not ref_dt:
                continue
            days = (now - ref_dt).days
            if days > config.LOSS_AUTO_DAYS and r["status"] != "已流失":
                conn.execute(
                    "UPDATE customers SET status = '已流失', updated_at = ? WHERE id = ?",
                    (now_str(), r["id"]),
                )
                conn.execute(
                    "INSERT INTO loss_records (customer_id, type, reason, operator_id, created_at) "
                    "VALUES (?,?,?,NULL,?)",
                    (r["id"], "确认流失", "自动规则：超过 %d 天未跟进" % config.LOSS_AUTO_DAYS, now_str()),
                )
                changed += 1
            elif days > config.LOSS_WARN_DAYS and r["status"] == "正常":
                conn.execute(
                    "UPDATE customers SET status = '流失预警', updated_at = ? WHERE id = ?",
                    (now_str(), r["id"]),
                )
                conn.execute(
                    "INSERT INTO loss_records (customer_id, type, reason, operator_id, created_at) "
                    "VALUES (?,?,?,NULL,?)",
                    (r["id"], "流失预警", "自动规则：超过 %d 天未跟进" % config.LOSS_WARN_DAYS, now_str()),
                )
                changed += 1
        conn.commit()
    finally:
        conn.close()
    return changed
