[CmdletBinding()]
param(
    [string]$Model = "qwen3:14b"
)

$ErrorActionPreference = "Stop"

if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    throw "Windows Package Manager (winget) is required. Install App Installer from the Microsoft Store, then run this script again."
}

$tesseractPaths = @(
    "$env:ProgramFiles\Tesseract-OCR\tesseract.exe",
    "${env:ProgramFiles(x86)}\Tesseract-OCR\tesseract.exe",
    "$env:LOCALAPPDATA\Programs\Tesseract-OCR\tesseract.exe"
)
$tesseract = $tesseractPaths | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $tesseract -and -not (Get-Command tesseract -ErrorAction SilentlyContinue)) {
    Write-Host "Installing Tesseract OCR..."
    winget install --id UB-Mannheim.TesseractOCR -e --silent --accept-source-agreements --accept-package-agreements
} else {
    Write-Host "Tesseract OCR is already installed."
}

$ollama = (Get-Command ollama -ErrorAction SilentlyContinue).Source
if (-not $ollama -and (Test-Path "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe")) {
    $ollama = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
}
if (-not $ollama) {
    Write-Host "Installing Ollama..."
    winget install --id Ollama.Ollama -e --silent --accept-source-agreements --accept-package-agreements
    $ollama = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
}
if (-not (Test-Path $ollama)) {
    throw "Ollama was installed but its command was not found. Restart Windows, then run this script again."
}

try {
    Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 3 | Out-Null
} catch {
    Write-Host "Starting Ollama..."
    Start-Process $ollama -ArgumentList "serve" -WindowStyle Hidden
    Start-Sleep -Seconds 5
}

Write-Host "Downloading or checking $Model. The 14B model is approximately 9 GB and can take a while..."
& $ollama pull $Model
if ($LASTEXITCODE -ne 0) {
    throw "Ollama could not download $Model."
}
Write-Host "Done. Start JARVIS, open Settings, select Ollama, enter model $Model, and click Test AI connection."
