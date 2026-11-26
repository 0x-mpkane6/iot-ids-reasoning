param(
    [switch]$Flash,
    [string]$Port = 'COM3',
    [ValidateSet('Lab', 'LabV1', 'Baseline')][string]$Model = 'Lab',
    [ValidateRange(1, 100)][int]$Count = 12,
    [string]$WifiAdapter = 'Wi-Fi'
)
$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
Push-Location $repoRoot
try {
    if ($Flash) {
        $arduinoCli = Join-Path $env:LOCALAPPDATA 'Programs/Arduino IDE/resources/app/lib/backend/resources/arduino-cli.exe'
        & $arduinoCli compile --fqbn esp32:esp32:esp32doit-devkit-v1 firmware/esp32_gateway
        if ($LASTEXITCODE) { throw 'Firmware compilation failed' }
        & $arduinoCli upload --port $Port --fqbn esp32:esp32:esp32doit-devkit-v1 firmware/esp32_gateway
        if ($LASTEXITCODE) { throw 'Firmware upload failed' }
    }
    netsh wlan connect name=IoT-IDS-ESP32 interface=$WifiAdapter
    if ($LASTEXITCODE) { throw 'Connect to IoT-IDS-ESP32 first (demo password: iotdemo32)' }
    $gatewayAddress = $null
    for ($attempt = 0; $attempt -lt 20; $attempt++) {
        $gatewayAddress = Get-NetIPAddress -InterfaceAlias $WifiAdapter -AddressFamily IPv4 |
            Where-Object { $_.IPAddress -like '192.168.4.*' -and $_.AddressState -eq 'Preferred' } |
            Select-Object -First 1 -ExpandProperty IPAddress
        if ($gatewayAddress) { break }
        Start-Sleep -Seconds 1
    }
    if (-not $gatewayAddress) { throw 'Wi-Fi did not receive an ESP32 AP address' }
    $adapter = Get-NetAdapter -Name $WifiAdapter
    $captureInterface = '\Device\NPF_{' + $adapter.InterfaceGuid.ToString().Trim('{}') + '}'
    $modelPath = switch ($Model) {
        'Lab' { 'models/experiments/esp32_lab_rf_v2/RandomForest.joblib' }
        'LabV1' { 'models/experiments/esp32_lab_rf_v1/RandomForest.joblib' }
        'Baseline' { 'models/RandomForest/RandomForest.joblib' }
    }
    $scenarios = if ($Model -eq 'Lab') {
        @('normal', 'multiservice', 'healthcheck', 'unavailable', 'openscan', 'slow_scan', 'burst', 'scan')
    } else { @('normal', 'burst', 'unavailable', 'scan') }
    if (-not (Test-Path -LiteralPath $modelPath)) { throw "Missing model: $modelPath. See firmware/esp32_gateway/README.md for training instructions." }
    python scripts/demo/gateway_ids.py --interface $captureInterface --gateway-ip $gatewayAddress --serial-port $Port --count $Count --model $modelPath --scenarios $scenarios
    if ($LASTEXITCODE) { throw 'Gateway run failed; inspect its report directory' }
} finally {
    Pop-Location
}
