# -*- coding: utf-8 -*-
"""开发/调试入口（正常使用请用 run.py 或 start.bat）。"""
from crm import create_app

app = create_app()

if __name__ == "__main__":
    from crm import config
    app.run(host=config.HOST, port=config.PORT, threaded=True)
