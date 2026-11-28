param(
    [string]$Port = 'COM3',
    [ValidateRange(1, 100)][int]$Count = 8,
    [string]$LlmModel = 'gemini-3.5-flash-lite',
    [ValidateRange(1, 20)][int]$LlmMaxCalls = 6
)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    $env:PYTHONIOENCODING = 'utf-8'
    python -c "import openai, numpy, sklearn, joblib, serial"
    if ($LASTEXITCODE) { throw 'Missing dependencies: python -m pip install -r scripts/demo/requirements-gateway.txt -r requirements-reasoning.txt' }
    Write-Host 'Checking Gemini API with one small test request before connecting ESP32 Wi-Fi...'
    python scripts/demo/live_llm.py --model $LlmModel
    if ($LASTEXITCODE) { throw 'Gemini API check failed. Check quota, key and Internet. ESP32 demo has not started.' }
    Write-Host 'Keep Internet available through Ethernet/USB tethering while Wi-Fi connects to ESP32.'
    & ./scripts/demo/run_gateway.ps1 -Port $Port -Count $Count -Llm -LlmModel $LlmModel -LlmMaxCalls $LlmMaxCalls
    if ($LASTEXITCODE) { throw 'Demo failed; inspect the run logs.' }
} finally {
    Pop-Location
}
