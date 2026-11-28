# Demo hệ thống phát hiện xâm nhập IoT và phân tích cảnh báo bằng Gemini

## 1. Mở dự án

```powershell
cd E:\Downloads\iot\iot-ids-reasoning
$env:PYTHONIOENCODING = 'utf-8'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()
Clear-Host
```

## 2. Kết quả học máy trên IoTID20

Sáu mô hình được đánh giá trên tập test IoTID20.

```powershell
Import-Csv .\evaluation\baselines_summary.csv |
    Where-Object { $_.split -eq 'test' } |
    Select-Object model, rows, @{Name='Accuracy (%)';Expression={[math]::Round(100 * [double]$_.accuracy, 2)}}, @{Name='Macro-F1 (%)';Expression={[math]::Round(100 * [double]$_.macro_f1, 2)}} |
    Format-Table -AutoSize
```

## 3. ESP32 → Wi-Fi → RandomForest → Gemini

ESP32 tạo lưu lượng mạng. PC bắt gói, trích đặc trưng và phát hiện bất thường bằng RF lab v2. Gemini phân tích các cảnh báo được chọn và đưa ra giải thích cùng khuyến nghị.

```powershell
$demoStarted = Get-Date
powershell -ExecutionPolicy Bypass -File .\CHAY_DEMO_LLM.ps1 -Count 8
```

## 4. Kết quả lượt chạy

```powershell
$run = Get-ChildItem .\reports\esp32 -Directory -Filter 'gateway_*' |
    Where-Object { $_.CreationTime -ge $demoStarted -and (Test-Path (Join-Path $_.FullName 'summary.json')) } |
    Sort-Object CreationTime -Descending |
    Select-Object -First 1
if (-not $run) { throw 'Chua co luot demo hoan tat trong phien nay.' }
$summary = Get-Content (Join-Path $run.FullName 'summary.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$summary | Select-Object source, model_name, packets, flows, alerts, http_requests, expected_http_requests, http_delivery_complete, inference_ms_mean | Format-List
$summary.by_scenario | ConvertTo-Json -Depth 5
$summary.llm | Format-List
```

## 5. Giải thích cảnh báo từ Gemini

```powershell
$llmResults = Get-Content (Join-Path $run.FullName 'llm_results.jsonl') -Encoding UTF8 |
    ForEach-Object { $_ | ConvertFrom-Json }
$llmResults | Group-Object status | Select-Object Name, Count | Format-Table -AutoSize
$llmResults | Where-Object { $_.status -eq 'ok' } |
    Select-Object flow_id, returned_model, api_latency_s, alert_to_result_s, response |
    ConvertTo-Json -Depth 8
```

## 6. Kiểm chứng dữ liệu và dự đoán RF

```powershell
python scripts/demo/verify_gateway_run.py $run.FullName
```

## 7. Dữ liệu được lưu sau demo

```powershell
Get-ChildItem $run.FullName |
    Select-Object Name, Length |
    Format-Table -AutoSize
```

## 8. Kết quả thử nghiệm ESP32 đã lưu

Hai lượt test RF lab v2 đã lưu: 54/54 HTTP request được nhận; 0/90 flow đối chứng phát cảnh báo giả; 48/54 flow quét phát cảnh báo; phát hiện 6/6 đợt quét.

```powershell
Get-Content .\ESP32_RESULTS.md -Encoding UTF8 | Select-Object -First 72
```
