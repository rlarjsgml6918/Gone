# 서버를 창 없이 뒤에서 켭니다. (윈도우 로그인 때 자동으로 실행되도록 '서버 자동시작 켜기.bat'이 등록해 줘요)
# - 기본은 Tailscale 전용 모드예요 (집 와이파이 허용 APP_ALLOW_LAN은 켜지 않아요)
# - 이미 서버가 떠 있으면 아무것도 하지 않아요
# - 기록은 data\server.log 에 남아요 (비밀번호는 기록되지 않아요)
$ErrorActionPreference = "Stop"
$dir = $PSScriptRoot
Set-Location $dir
$port = if ($env:GSV_PORT) { [int]$env:GSV_PORT } else { 8000 }
Remove-Item Env:APP_ALLOW_LAN -ErrorAction SilentlyContinue

if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue | Where-Object { $_.LocalAddress -eq "0.0.0.0" }) { exit 0 }

New-Item -ItemType Directory -Force -Path (Join-Path $dir "data") | Out-Null

# 화면(빌드 결과)이 없으면 한 번 만들어요
if (-not (Test-Path (Join-Path $dir "frontend\dist\index.html"))) {
  Push-Location (Join-Path $dir "frontend")
  & npm run build *> $null
  Pop-Location
}

Start-Process -FilePath (Join-Path $dir "venv\Scripts\python.exe") `
  -ArgumentList "-X", "utf8", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "$port" `
  -WorkingDirectory $dir -WindowStyle Hidden `
  -RedirectStandardOutput (Join-Path $dir "data\server.log") -RedirectStandardError (Join-Path $dir "data\server.err.log")
