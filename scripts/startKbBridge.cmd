@echo off
setlocal
set ROOT=%~dp0..
python "%ROOT%\scripts\kbBridge.py" --runner local
