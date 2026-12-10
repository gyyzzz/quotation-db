@echo off
REM Windows 打包脚本
REM 使用前请确保已安装Python和PyInstaller

echo ====================================
echo 客户报价数据库管理系统 - 打包脚本
echo ====================================

REM 检查Python
python --version >nul 2>&1
if errorlevel 1 (
    echo 错误: 未找到Python，请先安装Python 3.10+
    pause
    exit /b 1
)

REM 安装依赖
echo 正在安装依赖...
pip install -r requirements.txt

REM 打包
echo 正在打包...
pyinstaller build.spec

if errorlevel 1 (
    echo 打包失败！
    pause
    exit /b 1
)

echo.
echo ====================================
echo 打包成功！
echo 输出目录: dist\QuotationDB\
echo ====================================
echo.
pause