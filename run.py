# -*- coding: utf-8 -*-
"""一键启动入口：自动初始化数据库 → 探测空闲端口 → 启动 waitress → 自动打开浏览器。
使用方式：双击 start.bat（或命令行 python run.py）。"""
import socket
import threading
import webbrowser

from crm import create_app, config


def port_free(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex((config.HOST, port)) != 0


def pick_port():
    for p in range(config.PORT, config.PORT + config.PORT_TRIES):
        if port_free(p):
            return p
    return config.PORT


def main():
    app = create_app()
    port = pick_port()
    url = "http://%s:%d/" % (config.HOST, port)
    print("[CRM] 初始化完成，访问地址：%s" % url)
    print("[CRM] 默认管理员账号：admin / admin123")
    threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    try:
        from waitress import serve
        print("[CRM] 使用 waitress 生产服务器启动（Ctrl+C 停止）")
        serve(app, host=config.HOST, port=port, threads=8)
    except ImportError:
        print("[CRM] waitress 不可用，回退 Flask 内置服务器")
        app.run(host=config.HOST, port=port, threaded=True)


if __name__ == "__main__":
    main()
