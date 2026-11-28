@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
where py >nul 2>nul
if errorlevel 1 goto usepython
py -3.12 -m venv .venv
if errorlevel 1 goto failed
goto install
:usepython
python -m venv .venv
if errorlevel 1 goto failed
:install
".venv\Scripts\python.exe" -m pip install -r BE\requirements-lock.txt
if errorlevel 1 goto failed
call npm ci --prefix FE
if errorlevel 1 goto failed
call npm run build --prefix FE
if errorlevel 1 goto failed
echo C?i ??t ho?n t?t. Ch?y TAO-ADMIN.cmd, sau ?? CHAY-DU-AN.cmd.
pause
exit /b 0
:failed
echo Ch?a c?i ??t xong. Ki?m tra Python 3.12, Node.js, k?t n?i m?ng v? l?i b?n tr?n.
pause
exit /b 1
