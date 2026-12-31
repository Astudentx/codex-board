@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0" || exit /b 1
where py.exe >nul 2>nul
if not errorlevel 1 (
  py.exe -3 -I -B -X utf8 install.py %*
) else (
  python.exe -I -B -X utf8 install.py %*
)
set "result=%errorlevel%"
if not "%result%"=="0" echo Check Python 3.9+, Codex CLI and the desktop login. See README.md.
popd
if not defined CI pause
exit /b %result%
