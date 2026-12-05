@echo off
rem ============================================================
rem  YACM - outils de release (menu)
rem  A placer a la racine de YACM, a cote de APP.py.
rem  1  Nettoyer tout le dossier (sauf PYTHON et ce script)
rem  2  Nettoyer USERDATA uniquement
rem  3  Zipper une release USER  -> RELEASES\YACM_<VERSION>_USER.zip
rem  4  Zipper une release DEV   -> RELEASES\YACM_<VERSION>_DEV.zip
rem  5  Nettoyer USERDATA puis zipper la release USER
rem  6  Nettoyer USERDATA puis zipper la release DEV
rem  USER : sans ref_v36, sans tests, sans outils de migration V3.6
rem         (garde le dossier exemples : pack d'exemple, donnees du test d'installation).
rem  DEV  : tout, sauf les exclusions communes ci-dessous.
rem  Le nom du ZIP vient du fichier VERSION ; il contient un dossier YACM.
rem  Exclus du ZIP : USERDATA, PYTHON, OLD, RELEASES, __pycache__,
rem  .pytest_cache, .git, docs_site, *.pyc, *.zip, *.log
rem  Necessite Windows 10 ou plus recent (tar, robocopy, choice).
rem ============================================================
setlocal EnableExtensions
cd /d "%~dp0"
set "SELF=%~nx0"

if not exist "APP.py" (
    echo ERREUR : APP.py introuvable. Placez ce script a la racine de YACM.
    pause
    exit /b 1
)

:menu
cls
echo ============================================================
echo   YACM - outils de release
echo   Dossier : %CD%
echo ============================================================
echo.
echo   1 - Nettoyer TOUT le dossier (sauf PYTHON et ce script)
echo   2 - Nettoyer USERDATA uniquement
echo   3 - Zipper une release USER
echo   4 - Zipper une release DEV
echo   5 - Nettoyer USERDATA puis zipper la release USER
echo   6 - Nettoyer USERDATA puis zipper la release DEV
echo   0 - Quitter
echo.
choice /c 1234560 /n /m "Votre choix : "
if errorlevel 7 goto :quitter
if errorlevel 6 goto :opt6
if errorlevel 5 goto :opt5
if errorlevel 4 goto :opt4
if errorlevel 3 goto :opt3
if errorlevel 2 goto :opt2
if errorlevel 1 goto :opt1
goto :menu

:opt1
call :clean_tout
goto :retour
:opt2
call :clean_userdata
goto :retour
:opt3
call :zipper USER
goto :retour
:opt4
call :zipper DEV
goto :retour
:opt5
call :clean_userdata
if errorlevel 1 goto :retour
call :zipper USER
goto :retour
:opt6
call :clean_userdata
if errorlevel 1 goto :retour
call :zipper DEV
goto :retour

:retour
echo.
pause
goto :menu

:quitter
endlocal
exit /b 0

rem ------------------------------------------------------------
:confirmer
rem  usage : call :confirmer  (errorlevel 1 si refus)
set "REP="
set /p "REP=Tapez OUI pour confirmer : "
if /i "%REP%"=="OUI" exit /b 0
echo Annule.
exit /b 1

rem ------------------------------------------------------------
:clean_tout
echo.
echo ATTENTION : tout sera SUPPRIME dans
echo   %CD%
echo sauf le dossier PYTHON et le fichier %SELF%.
echo Sont donc supprimes : USERDATA, RELEASES, le code, la documentation...
echo.
echo Elements concernes :
for /f "delims=" %%I in ('dir /b /a') do call :lister "%%~I"
echo.
call :confirmer
if errorlevel 1 exit /b 1
for /f "delims=" %%I in ('dir /b /a') do call :supprimer "%%~I"
echo.
echo Nettoyage termine.
exit /b 0

:lister
if /i "%~1"=="PYTHON" exit /b 0
if /i "%~1"=="%SELF%" exit /b 0
echo    %~1
exit /b 0

:supprimer
if /i "%~1"=="PYTHON" exit /b 0
if /i "%~1"=="%SELF%" exit /b 0
if exist "%~1\" (
    rmdir /s /q "%~1"
) else (
    del /f /q "%~1"
)
exit /b 0

rem ------------------------------------------------------------
:clean_userdata
echo.
if not exist "USERDATA\" (
    echo USERDATA n'existe pas : rien a nettoyer.
    exit /b 0
)
echo ATTENTION : le dossier USERDATA sera SUPPRIME avec tout son contenu
echo (projets, exports, styles, configuration, langue choisie, journaux).
echo Il sera recree par YACM au prochain lancement.
echo.
call :confirmer
if errorlevel 1 exit /b 1
rmdir /s /q "USERDATA"
if exist "USERDATA\" (
    echo ERREUR : USERDATA n'a pas pu etre supprime ^(fichier ouvert ? YACM est-il ferme ?^).
    exit /b 1
)
echo USERDATA supprime.
exit /b 0

rem ------------------------------------------------------------
:zipper
rem  usage : call :zipper USER|DEV
set "MODE=%~1"
echo.
if not exist "VERSION" (
    echo ERREUR : fichier VERSION introuvable.
    exit /b 1
)
set "VER="
for /f "usebackq delims=" %%V in ("VERSION") do if not defined VER set "VER=%%V"
if not defined VER (
    echo ERREUR : fichier VERSION vide.
    exit /b 1
)
set "OUT=RELEASES"
set "STAGE=%OUT%\_staging"
set "ZIP=%OUT%\YACM_%VER%_%MODE%.zip"
echo Version : %VER%   Mode : %MODE%
if not exist "%OUT%" mkdir "%OUT%"
if exist "%STAGE%" rmdir /s /q "%STAGE%"
mkdir "%STAGE%"
echo Copie des fichiers de la release...
robocopy "." "%STAGE%\YACM" /E /XD USERDATA PYTHON OLD RELEASES __pycache__ .pytest_cache .git docs_site .idea .vscode /XF *.pyc *.pyo *.zip *.log Thumbs.db .git .DS_Store /NFL /NDL /NJH /NJS /NP
if errorlevel 8 (
    echo ERREUR pendant la copie.
    if exist "%STAGE%" rmdir /s /q "%STAGE%"
    exit /b 1
)
if /i "%MODE%"=="USER" (
    if exist "%STAGE%\YACM\ref_v36" rmdir /s /q "%STAGE%\YACM\ref_v36"
    if exist "%STAGE%\YACM\tools\warhammer_v36" rmdir /s /q "%STAGE%\YACM\tools\warhammer_v36"
    if exist "%STAGE%\YACM\tests" rmdir /s /q "%STAGE%\YACM\tests"
)
if exist "%ZIP%" del /f /q "%ZIP%"
echo Creation de %ZIP% ...
tar -a -c -f "%ZIP%" -C "%STAGE%" YACM
set "ERR=%errorlevel%"
if exist "%STAGE%" rmdir /s /q "%STAGE%"
if not "%ERR%"=="0" (
    echo ERREUR pendant la creation du ZIP.
    exit /b 1
)
for %%A in ("%ZIP%") do (
    echo.
    echo OK : %%~fA  ^(%%~zA octets^)
)
exit /b 0
