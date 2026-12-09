@echo off
rem Alexandria: double-click to open the interactive mode; drop documents or folders on this file to import them.
chcp 65001 > nul
cd /d "%~dp0"
set "PY=python"
where python > nul 2> nul || set "PY=py"
where %PY% > nul 2> nul
if errorlevel 1 (
    echo Não encontrei o Python. Instale o Python 3.11 ou mais novo em https://www.python.org/downloads/
    echo e marque a opção "Add python.exe to PATH" durante a instalação. Depois, abra o Alexandria de novo.
    pause
    exit /b 1
)
if not exist "bin\llama\llama-server.exe" (
    echo Primeira vez: vou instalar o que o Alexandria precisa.
    %PY% instalar.py
    if errorlevel 1 goto end
)
if "%~1"=="" (
    %PY% alexandria.py
) else (
    %PY% alexandria.py import %*
    pause
    exit /b
)
:end
if errorlevel 1 pause
