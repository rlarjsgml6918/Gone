@echo off
chcp 65001 >nul
echo.
echo  8000번 포트로 켜져 있는 서버를 끕니다. (개발 중인 다른 서버도 8000번이면 같이 꺼져요)
echo.
powershell -NoProfile -Command "$c = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue; if ($c) { $c | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }; Write-Host '  서버를 껐어요.' } else { Write-Host '  켜져 있는 서버가 없어요.' }"
echo.
pause
