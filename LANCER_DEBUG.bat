@echo off
rem Lance YACM avec une console et un journal USERDATA\debug.log (à joindre en cas de bug).
cd /d "%~dp0"
echo Niveau de log :
echo   1 = erreurs  (exceptions et plantages seulement)
echo   2 = normal   (+ avertissements et actions de l'appli)   [defaut]
echo   3 = detail   (+ messages internes de Qt, sans souris ni texte)
echo   4 = tout     (absolument tout, souris comprise - tres volumineux)
echo   5 = diagnostic (comme normal + infos machine et mesures de performance)
set N=2
set /p N=Choix [2] : 
set L=normal
if "%N%"=="1" set L=erreurs
if "%N%"=="3" set L=detail
if "%N%"=="4" set L=tout
if "%N%"=="5" set L=diagnostic
set PYTHONFAULTHANDLER=1
set PYTHONUNBUFFERED=1
rem le mode dev de Python ralentit l'appli : on ne l'utilise pas pour les mesures (diagnostic)
set DEVOPT=-X dev
if "%L%"=="diagnostic" set DEVOPT=
if exist "python\python.exe" ( "python\python.exe" %DEVOPT% APP.py --debug=%L% ) else ( python %DEVOPT% APP.py --debug=%L% )
pause
