@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo.
echo  폰 등 다른 기기에서 접속할 때 쓸 비밀번호를 정합니다.
echo  (이 PC에서 직접 쓸 때는 비밀번호가 필요 없습니다)
echo.
venv\Scripts\python.exe -X utf8 set_password.py
echo.
pause
