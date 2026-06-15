@echo off
:: Administrator huquqlarini tekshirish
net session >nul 2>&1
if %errorLevel% == 0 (
    goto :run
) else (
    echo Administrator huquqlari talab qilinadi...
    powershell -Command "Start-Process '%~f0' -Verb RunAs"
    exit /b
)

:run
cd /d "C:\Users\LOQ\Desktop\Jarvis-MK37-main"
python main.py
