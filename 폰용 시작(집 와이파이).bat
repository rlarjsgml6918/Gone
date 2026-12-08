@echo off
chcp 65001 >nul
echo.
echo  === Geoni's Stock Vibe (폰 접속용 시작 / 집 와이파이 + Tailscale) ===
echo.
echo  [주의] 집 와이파이에서도 접속할 수 있는 모드입니다. 집에서만 쓰세요.
echo  기숙사·학교·카페 와이파이에서는 "폰용 시작.bat"(Tailscale 전용)을 쓰세요.
echo.
choice /c YN /m "지금 집 와이파이입니까"
if errorlevel 2 exit /b
set APP_ALLOW_LAN=1
cd /d "%~dp0"
echo.
findstr /b /c:"APP_PASSWORD_HASH=" .env >nul 2>&1
if %errorlevel% neq 0 (
  echo  [!] 다른 기기용 비밀번호가 아직 없습니다.
  echo      지금 시작하면 이 PC에서만 쓸 수 있고, 폰은 막힙니다.
  echo      폰에서 쓰려면 먼저 "비밀번호 설정.bat"을 실행하세요.
  echo.
)
echo  화면을 새로 만드는 중...
pushd frontend
call npm run build >nul
if %errorlevel% neq 0 (
  echo  [!] 화면 빌드에 실패했습니다. frontend 폴더에서 npm install 후 다시 시도하세요.
  popd
  pause
  exit /b 1
)
popd
echo.

echo  폰 브라우저에서 아래 주소 중 폰과 같은 와이파이(또는 Tailscale)의 주소로 접속하세요:
powershell -NoProfile -Command "Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -match '^(192\.168|10\.|172\.(1[6-9]|2\d|3[01])|100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7]))\.' } | ForEach-Object { '    http://' + $_.IPAddress + ':8000' }"
echo.
echo  이 PC에서는 http://localhost:8000 으로 열면 됩니다. 끄려면 이 창에서 Ctrl+C.
echo.
venv\Scripts\python.exe -X utf8 -m uvicorn main:app --host 0.0.0.0 --port 8000
pause
