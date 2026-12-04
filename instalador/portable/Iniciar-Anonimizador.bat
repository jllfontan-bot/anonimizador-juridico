@echo off
rem Lanzador da version portatil (o .vbs esta bloqueado en moitos equipos).
rem pythonw non abre consola: esta xanela negra amosa o aviso e a barra de carga,
rem e pecha soa. cls borra a advertencia de cmd ao arrincar dende un cartafol de rede.
cls
title Anonimizador - abrindo / abriendo
set "PROGRESO=%TEMP%\anonimizador_progreso_%RANDOM%%RANDOM%.txt"
start "" "%~dp0runtime\python\pythonw.exe" -E -s -m arranque_portable "%PROGRESO%"

setlocal enabledelayedexpansion
set "TIRA=##############################.............................."
set P=0
set VISTO=-1
set SEGUNDOS=0
:agarda
if exist "!PROGRESO!" (set /p P=<"!PROGRESO!") 2>nul
if not "!P!"=="!VISTO!" call :debuxar
if !P! geq 100 goto listo
timeout /t 1 /nobreak >nul
set /a SEGUNDOS+=1
if !SEGUNDOS! lss 300 goto agarda
echo.
echo   Se o programa non se abriu, executa Diagnostico.bat
echo   Si el programa no se ha abierto, ejecute Diagnostico.bat
timeout /t 30 /nobreak >nul
goto fin
:listo
timeout /t 6 /nobreak >nul
:fin
del "!PROGRESO!" "!PROGRESO!.tmp" >nul 2>&1
exit

:debuxar
set VISTO=!P!
set /a INICIO=30-P*30/100
cls
echo.
echo   Abrindo o Anonimizador...
echo   A primeira vez pode tardar un par de minutos.
echo   NON faga dobre clic outra vez.
echo.
echo   Abriendo el Anonimizador...
echo   La primera vez puede tardar un par de minutos.
echo   NO vuelva a hacer doble clic.
echo.
echo   [!TIRA:~%INICIO%,30!]  !P! %%
echo.
echo   Esta xanela pecha soa. / Esta ventana se cierra sola.
goto :eof
