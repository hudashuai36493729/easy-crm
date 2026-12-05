@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo   CRM 客户关系管理系统 - 一键启动
echo ============================================
python run.py
if errorlevel 1 (
    echo.
    echo [错误] 启动失败，请确认已安装 Python 3.10+ 并执行过 pip install -r requirements.txt
    pause
)
