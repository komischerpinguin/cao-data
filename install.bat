@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

set "NO_PAUSE=0"
if /i "%~1"=="--no-pause" set "NO_PAUSE=1"

echo ==================================================
echo   Cai dat moi truong Facebook Group to Page
echo ==================================================
echo.

set "PYTHON_CMD="
python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 set "PYTHON_CMD=python"

if not defined PYTHON_CMD (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
    if not errorlevel 1 set "PYTHON_CMD=py -3"
)

if not defined PYTHON_CMD (
    echo [LOI] Khong tim thay Python 3.10 tro len.
    echo Vui long tai va cai dat Python tai: https://www.python.org/downloads/
    echo Luu y: Tick chon "Add python.exe to PATH" khi cai dat.
    goto :fail
)

echo [1/4] Kiem tra phien ban Python:
%PYTHON_CMD% --version
if errorlevel 1 goto :fail
echo.

echo [2/4] Kiem tra pip va cai dat thu vien tu requirements.txt...
%PYTHON_CMD% -m pip --version >nul 2>&1
if errorlevel 1 (
    echo [INFO] Chua co pip, dang khoi tao bang ensurepip...
    %PYTHON_CMD% -m ensurepip --upgrade
    if errorlevel 1 goto :fail
)

if not exist "requirements.txt" (
    echo [LOI] Khong tim thay tep requirements.txt trong thu muc hien tai.
    goto :fail
)

%PYTHON_CMD% -m pip install -r requirements.txt
if errorlevel 1 goto :fail
echo.

echo [3/4] Kiem tra thu muc du lieu va cau hinh...
if not exist "data\drafts" mkdir "data\drafts"
if errorlevel 1 goto :fail

if not exist "data\history.json" (
    echo [INFO] Khoi tao data\history.json mac dinh...
    %PYTHON_CMD% -c "from pathlib import Path; Path('data/history.json').write_text('{\n  \"posts\": {}\n}\n', encoding='utf-8')"
    if errorlevel 1 goto :fail
)

if not exist "config\sources.json" (
    echo [CANH BAO] Chua co config\sources.json. Hay tao hoac kiem tra lai tep cau hinh truoc khi chay.
)
echo.

echo [4/4] Xac minh thu vien va script workflow...
%PYTHON_CMD% -c "import PIL; print('[OK] Pillow:', PIL.__version__)"
if errorlevel 1 goto :fail

%PYTHON_CMD% ".agents\skills\fb-group-to-page\scripts\fb_workflow.py" --help >nul
if errorlevel 1 goto :fail
echo [OK] fb_workflow.py san sang hoat dong.
echo.

echo ==================================================
echo   CAI DAT HOAN TAT THANH CONG!
echo ==================================================
if "%NO_PAUSE%"=="0" pause
exit /b 0

:fail
echo.
echo ==================================================
echo   CAI DAT THAT BAI! Vui long kiem tra thong bao o tren.
echo ==================================================
if "%NO_PAUSE%"=="0" pause
exit /b 1
