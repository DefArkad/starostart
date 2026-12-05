# Запуск «Староста Хелпер» одной командой: .\start.ps1
# Первый раз ставит зависимости и собирает сайт, потом просто запускает сервер
$root = $PSScriptRoot

if (-not (Test-Path "$root\backend\.venv")) {
    Write-Host "Ставлю зависимости сервера..."
    python -m venv "$root\backend\.venv"
    & "$root\backend\.venv\Scripts\pip" install -q -r "$root\backend\requirements.txt"
}

if (-not (Test-Path "$root\frontend\dist")) {
    Write-Host "Собираю сайт..."
    Push-Location "$root\frontend"
    npm install
    npm run build
    Pop-Location
}

Write-Host "Открывайте http://localhost:8000  (вход: starosta / starosta)"
Set-Location "$root\backend"
& .\.venv\Scripts\python -m uvicorn app.main:app --port 8000
