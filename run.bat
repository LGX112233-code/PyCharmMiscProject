@echo off
echo ========================================
echo   个人财务记账与消费分析系统
echo ========================================
echo.
echo [1/2] 安装依赖...
cd /d "%~dp0finance_app"
pip install -r requirements.txt -q
echo.
echo [2/2] 启动服务器...
echo.
echo 访问地址: http://localhost:5000
echo 演示账号: demo / demo123
echo 按 Ctrl+C 停止服务器
echo.
python app.py
pause
