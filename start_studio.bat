@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "URL=http://127.0.0.1:8765"
powershell -NoProfile -Command "try { $r = Invoke-WebRequest '%URL%/api/health' -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } } catch {}; exit 1"
if %errorlevel%==0 (
    echo Studio server is already running at %URL%
    start "" "%URL%"
    exit /b 0
)
echo Starting AI Explainer Factory Studio on %URL% ...
start "" /b powershell -NoProfile -Command "for ($i=0; $i -lt 30; $i++) { try { $r = Invoke-WebRequest '%URL%/api/health' -UseBasicParsing -TimeoutSec 1; if ($r.StatusCode -eq 200) { Start-Process '%URL%'; exit 0 } } catch {}; Start-Sleep -Milliseconds 300 }"
python -u scripts/studio_server.py --port 8765
pause
