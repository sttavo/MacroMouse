@echo off
REM Gera dist\MacroMouse.exe (arquivo unico, sem janela de terminal)
python -m pip install -r requirements-dev.txt || exit /b 1
python -m PyInstaller --noconfirm --clean --onefile --windowed --name MacroMouse MacroMouse.pyw || exit /b 1
echo.
echo Pronto: dist\MacroMouse.exe
