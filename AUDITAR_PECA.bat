@echo off
chcp 65001 >nul
setlocal
title PrevIA - auditor de peca

rem UTF-8 no console e no Python: sem isso os acentos do relatorio saem
rem trocados na janela preta.
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1

rem A camada de dados e compartilhada; o engine le sempre desta variavel.
if "%ORBIS_BASES_DIR%"=="" set ORBIS_BASES_DIR=O:\bases

cd /d "%~dp0engine"

where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo Python nao encontrado no PATH.
  echo Abra o prompt onde ele esteja disponivel e rode:
  echo   python auditar_interativo.py "caminho\da\peca.docx"
  echo.
  pause
  exit /b 1
)

rem %* repassa o arquivo arrastado para cima do .bat. Sem arquivo, o script
rem pergunta o caminho.
python auditar_interativo.py %*

echo.
pause
