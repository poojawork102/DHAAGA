@echo off
REM ---------------------------------------------------------------
REM  DHAAGA: start the API and the website on this laptop.
REM  Double-click this file, or run it from Command Prompt.
REM  API:     http://127.0.0.1:8000/docs
REM  Website: http://localhost:3000
REM ---------------------------------------------------------------
setlocal
cd /d "%~dp0"

where python >nul 2>nul || (echo Python 3.12 is not installed. Get it from python.org, tick "Add to PATH", then run this again. & pause & exit /b 1)
where npm >nul 2>nul || (echo Node.js is not installed. Get the LTS version from nodejs.org, then run this again. & pause & exit /b 1)

if not exist backend\.env (
  echo backend\.env is missing. Copy backend\.env.example to backend\.env and fill in DATABASE_URL.
  pause & exit /b 1
)

echo [1/4] Python packages...
if not exist backend\.venv ( python -m venv backend\.venv )
call backend\.venv\Scripts\activate.bat
pip install -q -r backend\requirements-dev.txt || (echo pip install failed. & pause & exit /b 1)

echo [2/4] Website packages...
findstr /c:"NEXT_PUBLIC_API_URL=/api" frontend\.env.local >nul 2>nul || ( copy /y frontend\.env.example frontend\.env.local >nul )
if not exist frontend\node_modules ( pushd frontend & call npm install & popd )

where ollama >nul 2>nul && (
  ollama list | findstr /i "qwen3.5" >nul || echo Tip: run "ollama pull qwen3.5:2b" once so AI steps can run privately on this laptop.
) || (
  echo Note: Ollama is not installed, so AI steps are blocked and DHAAGA uses pre-written answers. See docs\SECURITY.md.
)

echo [3/4] Starting the API on http://127.0.0.1:8000 ...
start "DHAAGA API" cmd /k "cd /d %~dp0backend && .venv\Scripts\activate.bat && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

echo [4/4] Starting the website on http://localhost:3000 ...
start "DHAAGA website" cmd /k "cd /d %~dp0frontend && npm run dev"

timeout /t 8 /nobreak >nul
start http://localhost:3000
echo.
echo Both are running in their own windows. Close those windows to stop them.
echo Sign in with any demo account, password: dhaaga@2026
endlocal
