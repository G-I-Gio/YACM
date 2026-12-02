@echo off
rem Test d'installation de YACM : verifie Python, Qt, polices, rendu des cartes, enregistrement, export PDF.
rem Le rapport est ecrit dans USERDATA\RAPPORT_INSTALLATION.txt (a envoyer au developpeur en cas de probleme).
cd /d "%~dp0"
if exist "python\python.exe" (
    "python\python.exe" tools\verifier_installation.py
) else (
    python tools\verifier_installation.py
)
echo.
pause
