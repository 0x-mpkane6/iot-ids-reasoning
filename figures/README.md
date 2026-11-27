# Confusion matrices cho báo cáo

`rq1-confusion-matrices.png` là **một hình trang dọc, 3 hàng × 2 cột** gồm confusion matrix của sáu mô hình trên cùng 46.194 flow test IoTID20. Dòng là nhãn thật, cột là nhãn dự đoán; số trong ô là số flow (giá trị từ 1.000 trở lên được rút gọn theo đơn vị nghìn `k`, số chính xác nằm trong CSV). Màu biểu diễn tỷ lệ trong **từng lớp thật** (chuẩn hóa theo dòng), nên các lớp ít mẫu vẫn có thể so sánh trực quan. Nhãn rút gọn `MITM` trên hình chỉ lớp `MITM ARP Spoofing`; DT, RF và KNN là tên viết tắt của ba mô hình học máy truyền thống.

Tạo lại từ các CSV đã đánh giá, không train hay đánh giá lại mô hình:

```powershell
python scripts/figure/confusion_matrices.py
```

Cần `seaborn`, `matplotlib`, `pandas` và `numpy`. Script đối chiếu nhãn, số mẫu, độ chính xác và checksum tập test giữa các mô hình trước khi vẽ. Hình được lưu ở 300 dpi.

`rq4-validation-threshold-heatmap.png` là heatmap quét ngưỡng trên **validation** cho RQ4. Hai panel xếp trên dưới lần lượt biểu diễn tỷ lệ lời gọi so với alert ban đầu và tỷ lệ toàn bộ lỗi RF được chuyển tiếp; khung màu cam đánh dấu $\tau=0.70$, $\theta=0.99$. Tạo lại bằng `python scripts/reasoning/plot_routing_heatmap.py`. Số liệu mỗi ô nằm ở `reports/reasoning/routing_audit/heatmap_validation_grid.csv`.

Cả hai hình dùng cỡ chữ nguồn đủ lớn để khi đặt ở bề ngang nội dung khoảng 16 cm trong báo cáo, chữ vẫn lớn hơn 8 pt. Nếu thu hình nhỏ hơn bề ngang này, cần kiểm tra lại cỡ chữ sau khi biên dịch.
