@echo off
title Halcyon Qwen4-35B (512K) - Chat: http://127.0.0.1:8081/chat
set "PYTHONUTF8=1"
set "PYTHONUNBUFFERED=1"
cd /d "D:/AI-Models/halcyon-src/terminal"
echo ============================================================
echo   Halcyon Qwen4-35B-A3B (512K context, PolyStrata engine)
echo   Chat UI (auto-opens when ready): http://127.0.0.1:8081/chat
echo   Monitor dashboard              : http://127.0.0.1:8081/
echo   API Base : http://127.0.0.1:8081/v1  (key: local)
echo   Keep this window open. Close window or Ctrl+C to stop.
echo ============================================================
"D:/AI-Models/halcyon-src/.venv/Scripts/python.exe" "D:/AI-Models/halcyon-runtime/preflight_ram.py"
start "" "D:/AI-Models/halcyon-src/.venv/Scripts/pythonw.exe" "D:/AI-Models/halcyon-runtime/open_chat_when_ready.py"
"D:/AI-Models/halcyon-src/.venv/Scripts/python.exe" -u -m serve.server --engine strata --config "D:/AI-Models/halcyon-runtime/halcyon-fixed.json" --host 127.0.0.1 --port 8081 --tokenizer "D:/AI-Models/tokenizer"
echo.
echo Server exited.
pause >nul
