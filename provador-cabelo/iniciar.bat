@echo off
chcp 65001 >nul
title Provador de Cabelo FiveM
cd /d "%~dp0"

rem --- acha o Blender (ou use o caminho salvo em blender.txt) ---
set "BLENDER="
if exist blender.txt set /p BLENDER=<blender.txt
if not defined BLENDER (
  for /d %%D in ("C:\Program Files\Blender Foundation\Blender*") do set "BLENDER=%%D\blender.exe"
)
if not exist "%BLENDER%" (
  echo Nao achei o Blender.
  echo Crie um arquivo blender.txt nesta pasta com o caminho do blender.exe, por exemplo:
  echo C:\Program Files\Blender Foundation\Blender 4.2\blender.exe
  pause
  exit /b 1
)
echo Usando: %BLENDER%
start "" http://localhost:8765
"%BLENDER%" -b --factory-startup --python "%~dp0servidor\servidor.py" -- --porta 8765
pause
