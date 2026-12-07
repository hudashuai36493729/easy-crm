# -*- coding: utf-8 -*-
"""全局配置。所有可调参数集中在此文件（决策节点 D3/D9/D12 的落地）。"""
import os
from datetime import timedelta

# 项目根目录 = crm 包的上一级
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

HOST = "127.0.0.1"
# 决策 D12：参考项目默认 8080，实测本机 8080 被 node 进程(PID 21212)占用，
# 因此主端口定为 8081；启动时若仍被占用则自动顺延至 +10 以内第一个空闲端口。
# 云端部署（Render/HF Spaces 等）通过 PORT 环境变量注入端口。
PORT = int(os.environ.get("PORT") or 8081)
PORT_TRIES = 10

# 云端部署可通过 DATA_DIR 环境变量重定向数据目录（如持久化挂载盘）
DATA_DIR = os.environ.get("DATA_DIR") or os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "crm.db")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
SECRET_FILE = os.path.join(DATA_DIR, ".secret_key")

SYSTEM_NAME = "Easy CRM"

# 会话（决策 D7：session 登录）
SESSION_HOURS = 8
PERMANENT_SESSION_LIFETIME = timedelta(hours=SESSION_HOURS)

# 分页
PAGE_SIZE = 10

# 文件上传（决策 D10 附属：上传能力对齐参考项目 FileController）
MAX_UPLOAD_SIZE = 20 * 1024 * 1024  # 20MB
ALLOWED_UPLOAD_EXTS = {
    "pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "txt", "md", "csv",
    "zip", "rar", "7z", "png", "jpg", "jpeg", "gif", "bmp", "webp",
}

# 客户流失自动检测规则（决策 D11：对齐参考项目"Spring 定时器检测流失"）
LOSS_WARN_DAYS = 30   # 距最近一次跟进超过 30 天 -> 标记"流失预警"
LOSS_AUTO_DAYS = 90   # 距最近一次跟进超过 90 天 -> 自动确认流失
