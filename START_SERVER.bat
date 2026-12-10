@echo off
chcp 65001 >nul
title Server Trac Nghiem Online - Hoat Dong 4: Pin Dien Hoa
cd /d "%~dp0"

echo ====================================================================
echo   KHOI DONG APP TRAC NGHIEM ONLINE - PIN DIEN HOA (HOAT DONG 4)
echo ====================================================================
echo.
echo Dang mo Bang dieu khien Giao vien tai: http://127.0.0.1:5000/teacher
echo Ma PIN mac dinh: 2026
echo.
echo Luu y: Neu dien thoai hoc sinh cung mang Wi-Fi khong truy cap duoc,
echo hay cho phep Python qua Windows Firewall (Private/Public network).
echo Nhan Ctrl+C hoac dong cua so nay de tat server sau khi day xong.
echo ====================================================================
echo.

start "" cmd /c "timeout /t 2 /nobreak >nul & start http://127.0.0.1:5000/teacher"
python app.py
pause
