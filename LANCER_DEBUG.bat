@echo off
rem Lance YACM avec une console et un journal USERDATA\debug.log (à joindre en cas de bug).
cd /d "%~dp0"
echo Niveau de log :
echo   1 = erreurs  (exceptions et plantages seulement)
echo   2 = normal   (+ avertissements et actions de l'appli)   [defaut]
echo   3 = detail   (+ messages internes de Qt, sans souris ni texte)
echo   4 = tout     (absolument tout, souris comprise - tres volumineux)
set N=2
set /p N=Choix [2] : 
set L=normal
if "%N%"=="1" set L=erreurs
if "%N%"=="3" set L=detail
if "%N%"=="4" set L=tout
set PYTHONFAULTHANDLER=1
set PYTHONUNBUFFERED=1
if exist "python\python.exe" ( "python\python.exe" -X dev APP.py --debug=%L% ) else ( python -X dev APP.py --debug=%L% )
pause
