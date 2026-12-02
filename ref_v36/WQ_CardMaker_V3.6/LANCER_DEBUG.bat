@echo off
rem Même chose, mais avec une console pour voir les messages d'erreur.
cd /d "%~dp0"
if exist "python\python.exe" ( "python\python.exe" APP.py ) else ( python APP.py )
pause
