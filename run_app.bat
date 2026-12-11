@echo off
cd /d "%~dp0"
echo Starting ChemStock Lab Inventory at http://127.0.0.1:8050 ...
start "" http://127.0.0.1:8050
python app.py
pause
