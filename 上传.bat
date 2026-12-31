@echo off
chcp 65001 >nul
echo ===== 一键上传 GitHub BorderLord =====
cd /d "d:\TraeCN\Garth\Poker"
if not exist .git git init
git remote get-url origin >nul 2>&1 || git remote add origin https://github.com/CharleyFreshman/BorderLord.git
node "d:\TraeCN\Garth\upload-to-github.js" borderlord
echo.
pause
