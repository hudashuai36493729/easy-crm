# -*- coding: utf-8 -*-
"""应用工厂：配置、数据库初始化、蓝图注册、模板全局注入、错误页、流失检测后台线程。"""
import os
import threading
import time
from urllib.parse import urlencode

from flask import Flask, render_template, request

from . import auth, config
from .db import close_db, init_db


def load_secret_key():
    # 云端部署可用 SECRET_KEY 环境变量固定会话密钥（避免临时盘重启导致全员掉线）
    env_key = os.environ.get("SECRET_KEY")
    if env_key:
        return env_key
    os.makedirs(config.DATA_DIR, exist_ok=True)
    if os.path.exists(config.SECRET_FILE):
        with open(config.SECRET_FILE, "r", encoding="utf-8") as f:
            key = f.read().strip()
            if key:
                return key
    key = os.urandom(32).hex()
    with open(config.SECRET_FILE, "w", encoding="utf-8") as f:
        f.write(key)
    return key


def create_app():
    app = Flask(
        __name__,
        template_folder=os.path.join(config.BASE_DIR, "templates"),
        static_folder=os.path.join(config.BASE_DIR, "static"),
    )
    app.config.from_object(config)
    app.secret_key = load_secret_key()
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_SIZE
    app.config["PERMANENT_SESSION_LIFETIME"] = config.PERMANENT_SESSION_LIFETIME

    init_db(app)
    app.teardown_appcontext(close_db)

    # 注册全部业务蓝图
    from .blueprints import admin as admin_mod
    from .blueprints import auth as auth_mod
    from .blueprints import customer_ext as custext_mod
    from .blueprints import customers as cust_mod
    from .blueprints import dashboard as dash_mod
    from .blueprints import reports as rep_mod
    from .blueprints import sales as sales_mod
    from .blueprints import service as svc_mod

    for m in (auth_mod, dash_mod, cust_mod, custext_mod, sales_mod, svc_mod, rep_mod, admin_mod):
        app.register_blueprint(m.bp)

    from .menu import MENUS

    @app.context_processor
    def inject_globals():
        u = auth.current_user()
        return {
            "cur_user": u,
            "has_perm": auth.has_perm,
            "SYSTEM_NAME": config.SYSTEM_NAME,
            "MENUS": MENUS,
            "page_url": lambda page: request.path + "?" + urlencode({**request.args, "page": page}),
        }

    @app.errorhandler(403)
    def e403(e):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def e404(e):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def e500(e):
        return render_template("errors/500.html"), 500

    # 决策 D11：流失自动检测 —— 启动时执行一次 + 后台每小时巡检
    try:
        from .utils import run_loss_check
        run_loss_check()
    except Exception:
        pass
    _start_loss_worker()

    return app


def _start_loss_worker():
    def worker():
        while True:
            time.sleep(3600)
            try:
                from .utils import run_loss_check
                run_loss_check()
            except Exception:
                pass

    threading.Thread(target=worker, daemon=True).start()
