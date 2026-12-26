@echo off
rem Builds dist\Blackbox_Reader_V3.exe
cd /d "%~dp0"
py -m pip install --upgrade PyQt6 pyinstaller || goto failed
py -m PyInstaller --noconfirm Blackbox_Reader_V3.spec || goto failed
echo.
echo Done. The app is dist\Blackbox_Reader_V3.exe
pause
exit /b 0
:failed
echo.
echo The build did not finish. The reason is above.
pause
exit /b 1
