@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Starting AI Explainer Factory Studio on http://127.0.0.1:8765 ...
start "" "http://127.0.0.1:8765"
python scripts/studio_server.py --port 8765
pause
