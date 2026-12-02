@echo off
rem Lance l'éditeur. Utilise le Python embarqué (dossier "python") s'il existe, sinon le Python du système.
cd /d "%~dp0"
if exist "python\pythonw.exe" (
    start "" "python\pythonw.exe" APP.py
) else (
    start "" pythonw APP.py
)
