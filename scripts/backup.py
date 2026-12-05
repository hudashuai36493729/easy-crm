# -*- coding: utf-8 -*-
"""数据库备份脚本：把 data/crm.db 复制到 data/backups/ 并保留最近 30 份。
用法：python scripts/backup.py [备注]"""
import os
import shutil
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE, "data", "crm.db")
BACKUP_DIR = os.path.join(BASE, "data", "backups")
KEEP = 30


def main():
    if not os.path.exists(DB_PATH):
        print("[备份] 数据库不存在，跳过：%s" % DB_PATH)
        return
    os.makedirs(BACKUP_DIR, exist_ok=True)
    note = sys.argv[1].strip() if len(sys.argv) > 1 else ""
    stamp = time.strftime("%Y%m%d_%H%M%S")
    name = "crm_%s%s.db" % (stamp, "_" + note if note else "")
    target = os.path.join(BACKUP_DIR, name)
    shutil.copy2(DB_PATH, target)
    print("[备份] 已生成：%s" % target)
    # 清理旧备份，只保留最近 KEEP 份
    backups = sorted(
        (f for f in os.listdir(BACKUP_DIR) if f.startswith("crm_") and f.endswith(".db")),
        reverse=True,
    )
    for old in backups[KEEP:]:
        os.remove(os.path.join(BACKUP_DIR, old))
        print("[备份] 清理旧备份：%s" % old)


if __name__ == "__main__":
    main()
