@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    where py >nul 2>nul
    if errorlevel 1 (
        python -m venv .venv
    ) else (
        py -3 -m venv .venv
    )
    if errorlevel 1 goto erro
)

".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto erro
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto erro

echo.
echo Pronto. Agora voce pode abrir iniciar_assistente.bat.
pause
exit /b 0

:erro
echo.
echo Nao consegui preparar o ambiente Python. Confira se o Python esta instalado e tente novamente.
pause
exit /b 1
