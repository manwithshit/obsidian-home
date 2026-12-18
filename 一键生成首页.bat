@echo off
setlocal EnableExtensions
chcp 65001 >nul
title Obsidian Home - 首页生成器
set "PYTHONUTF8=1"
set "SCRIPT=%~dp0generate_obsidian_home.py"

set "PY_CMD="
py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>&1
if not errorlevel 1 set "PY_CMD=py -3"

if not defined PY_CMD (
    python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>&1
    if not errorlevel 1 set "PY_CMD=python"
)

if not defined PY_CMD (
    python3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>&1
    if not errorlevel 1 set "PY_CMD=python3"
)

if not defined PY_CMD (
    cls
    echo.
    echo   未检测到 Python 3.8 或更高版本。
    echo   请先前往 https://www.python.org/downloads/ 安装 Python 3
    echo   安装界面底部记得勾选 "Add python.exe to PATH"，完成后再双击本文件。
    echo.
    pause
    exit /b 1
)

if "%~1"=="" (
    %PY_CMD% "%SCRIPT%"
) else (
    %PY_CMD% "%SCRIPT%" "%~1"
)
set "EXIT_CODE=%ERRORLEVEL%"
if not "%EXIT_CODE%"=="0" (
    echo.
    pause
)
exit /b %EXIT_CODE%
