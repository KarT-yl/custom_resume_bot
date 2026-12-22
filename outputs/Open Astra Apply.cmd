@echo off
setlocal
set "ASTRA_ENTRY=%~dp0Astra Apply\launch.pyw"
set "ASTRA_DATA="
set "ASTRA_PORT="
set "PYTHONUTF8=1"
set "ASTRA_VERIFY="
if "%~1"=="--check" set "ASTRA_VERIFY=1"
powershell.exe -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; $folder=(Get-AppxPackage -Name 'OpenAI.CodexPrimaryRuntime*' | Sort-Object Version -Descending | Where-Object {Test-Path -LiteralPath (Join-Path $_.InstallLocation 'dependencies\python\pythonw.exe')} | Select-Object -First 1).InstallLocation; if(!$folder){throw 'Install the Codex workspace runtime first.'}; if($env:ASTRA_VERIFY){ & (Join-Path $folder 'dependencies\python\python.exe') -B $env:ASTRA_ENTRY --check; exit $LASTEXITCODE } else { & (Join-Path $folder 'dependencies\python\pythonw.exe') -B $env:ASTRA_ENTRY }"
if errorlevel 1 (
  echo Could not open Astra Apply. Ask Codex to check the workspace runtime.
  if not defined ASTRA_VERIFY pause
  exit /b 1
)
