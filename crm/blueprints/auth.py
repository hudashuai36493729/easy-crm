# -*- coding: utf-8 -*-
"""认证域：登录/退出/图片验证码/个人资料/修改密码。
验证码使用 Pillow 动态生成（决策 D8，DSH 自带 Pillow 零新依赖）。"""
import io
import random

from PIL import Image, ImageDraw, ImageFont
from flask import (Blueprint, flash, redirect, render_template, request, send_file,
                   session, url_for)

from .. import auth as authlib
from ..db import execute, query_one
from ..utils import log_action, now_str

bp = Blueprint("auth", __name__)

CAPTCHA_CHARS = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
_FONT_PATH = "C:/Windows/Fonts/arial.ttf"


def _font(size):
    try:
        return ImageFont.truetype(_FONT_PATH, size)
    except OSError:
        return ImageFont.load_default()


@bp.route("/captcha")
def captcha():
    code = "".join(random.choices(CAPTCHA_CHARS, k=4))
    session["captcha"] = code.lower()
    img = Image.new("RGB", (120, 40), (245, 247, 250))
    draw = ImageDraw.Draw(img)
    font = _font(26)
    for i, ch in enumerate(code):
        draw.text((8 + i * 28, 5), ch, font=font,
                  fill=(random.randint(0, 110), random.randint(0, 110), random.randint(0, 110)))
    for _ in range(40):
        draw.point((random.randint(0, 119), random.randint(0, 39)),
                   fill=(random.randint(110, 200),) * 3)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if authlib.current_user():
        return redirect(url_for("dashboard.index"))
    next_url = request.args.get("next", "")
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        code = request.form.get("captcha", "").strip().lower()
        if not code or session.get("captcha") != code:
            flash("验证码错误", "danger")
        else:
            u = query_one("SELECT * FROM users WHERE username = ?", (username,))
            if not u or not authlib.verify_password(password, u["password_hash"]):
                flash("用户名或密码错误", "danger")
            elif u["status"] != 1:
                flash("该账号已被停用，请联系管理员", "danger")
            else:
                authlib.login_user(u["id"])
                execute("UPDATE users SET last_login = ? WHERE id = ?", (now_str(), u["id"]))
                log_action("登录", "登录系统", "用户 %s 登录成功" % username)
                if next_url.startswith("/") and not next_url.startswith("//"):
                    return redirect(next_url)
                return redirect(url_for("dashboard.index"))
        session.pop("captcha", None)
    return render_template("login.html", next_url=next_url)


@bp.route("/logout")
def logout():
    log_action("登录", "退出系统", "退出登录")
    authlib.logout_user()
    return redirect(url_for("auth.login"))


@bp.route("/profile", methods=["GET", "POST"])
@authlib.login_required
def profile():
    u = authlib.current_user()
    if request.method == "POST":
        real_name = request.form.get("real_name", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip()
        execute("UPDATE users SET real_name=?, phone=?, email=? WHERE id=?",
                (real_name, phone, email, u["id"]))
        log_action("系统管理", "修改资料", "修改个人资料")
        flash("个人资料已保存", "success")
        return redirect(url_for("auth.profile"))
    return render_template("profile.html", u=u)


@bp.route("/profile/password", methods=["POST"])
@authlib.login_required
def change_password():
    u = authlib.current_user()
    old = request.form.get("old_password", "")
    new = request.form.get("new_password", "")
    confirm = request.form.get("confirm_password", "")
    if not authlib.verify_password(old, u["password_hash"]):
        flash("原密码错误", "danger")
    elif len(new) < 6:
        flash("新密码长度不能少于 6 位", "danger")
    elif new != confirm:
        flash("两次输入的新密码不一致", "danger")
    else:
        execute("UPDATE users SET password_hash=? WHERE id=?",
                (authlib.hash_password(new), u["id"]))
        log_action("系统管理", "修改密码", "修改登录密码")
        flash("密码修改成功，下次登录请使用新密码", "success")
    return redirect(url_for("auth.profile"))
