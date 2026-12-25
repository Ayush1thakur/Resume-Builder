# Starts the backend API and the frontend together, each in its own window. Close a window (or press Ctrl+C in it) to stop it.
$root = $PSScriptRoot
if (-not (Test-Path "$root\.venv\Scripts\ats.exe")) { Write-Host "Run the setup in COMMANDS.md first."; exit 1 }
Start-Process powershell -WorkingDirectory $root -ArgumentList "-NoExit", "-Command", "& '$root\.venv\Scripts\ats.exe' serve"
Start-Process powershell -WorkingDirectory "$root\frontend" -ArgumentList "-NoExit", "-Command", "npm run dev"
Write-Host "Backend: http://127.0.0.1:8765   Frontend: http://localhost:5173 (open this one)"
