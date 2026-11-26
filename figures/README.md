# Confusion matrices cho báo cáo

`rq1-confusion-matrices.png` là **một hình trang ngang** gồm confusion matrix của sáu mô hình trên cùng 46.194 flow test IoTID20. Dòng là nhãn thật, cột là nhãn dự đoán; số trong ô là số flow. Màu biểu diễn tỷ lệ trong **từng lớp thật** (chuẩn hóa theo dòng), nên các lớp ít mẫu vẫn có thể so sánh trực quan. Tên rút gọn `MITM / ARP` trên hình chỉ lớp `MITM ARP Spoofing`.

Tạo lại từ các CSV đã đánh giá, không train hay đánh giá lại mô hình:

```powershell
python scripts/figure/confusion_matrices.py
```

Cần `seaborn`, `matplotlib`, `pandas` và `numpy`. Script đối chiếu nhãn, số mẫu, độ chính xác và checksum tập test giữa các mô hình trước khi vẽ. Hình được lưu ở 300 dpi.
