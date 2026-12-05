# -*- coding: utf-8 -*-
"""SQLite 数据库访问层：连接管理、初始化（建表+种子）、查询辅助。"""
import os
import sqlite3

from flask import g

from . import config

SCHEMA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema.sql")


def get_conn():
    """新建独立连接（用于初始化、后台任务等无请求上下文的场景）。"""
    conn = sqlite3.connect(config.DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db():
    """取当前请求的连接（请求结束自动关闭）。"""
    if "db" not in g:
        g.db = get_conn()
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, args=()):
    """返回 list[dict]。"""
    cur = get_db().execute(sql, args)
    return [dict(r) for r in cur.fetchall()]


def query_one(sql, args=()):
    rows = query(sql, args)
    return rows[0] if rows else None


def execute(sql, args=()):
    """执行并提交，返回 cursor。"""
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return cur


def insert(sql, args=()):
    """插入并返回自增主键。"""
    return execute(sql, args).lastrowid


def init_db(app=None):
    """建表 + 首次播种。幂等：库不存在或 users 为空时执行种子。"""
    os.makedirs(config.DATA_DIR, exist_ok=True)
    os.makedirs(config.UPLOAD_DIR, exist_ok=True)
    os.makedirs(config.BACKUP_DIR, exist_ok=True)
    conn = get_conn()
    try:
        with open(SCHEMA_FILE, "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        conn.commit()
        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if user_count == 0:
            from .seed import seed_data
            seed_data(conn)
            conn.commit()
    finally:
        conn.close()
