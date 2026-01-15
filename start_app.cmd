
@echo off
echo Starting Brother Speedio Monitor...
echo Open http://localhost:8000 in your browser.
cd SpeedioMonitor\backend
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
pause
