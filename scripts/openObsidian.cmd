@echo off
setlocal
set ROOT=%~dp0..
set OBSIDIAN=%ROOT%\tools\Obsidian\Obsidian.exe
set VAULT=%ROOT%\wiki
set ENTRY=%VAULT%\index.md

if not exist "%OBSIDIAN%" (
  echo Obsidian executable not found: %OBSIDIAN%
  exit /b 1
)

if not exist "%ENTRY%" (
  echo Vault entry file not found: %ENTRY%
  exit /b 1
)

for /f %%i in ('python "%ROOT%\\scripts\\registerObsidianVault.py"') do set VAULT_ID=%%i

start "" "%OBSIDIAN%"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "Start-Sleep -Milliseconds 1500;" ^
  "$uri = 'obsidian://open?vault=' + [System.Uri]::EscapeDataString('%VAULT_ID%') + '&file=' + [System.Uri]::EscapeDataString('index.md');" ^
  "Start-Process $uri"
