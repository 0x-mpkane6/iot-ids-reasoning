# Tải dữ liệu IoTID20

CSV raw không được lưu trong Git vì vượt giới hạn kích thước file của GitHub.
Các tập processed và danh sách split được lưu trong repo.

Nguồn tác giả: [IoT Intrusion Dataset — IoTID20](https://sites.google.com/view/iot-network-intrusion-dataset/home).
Truy cập trang này và chọn Download để tải dữ liệu.

Giải nén và đặt file tại đường dẫn tính từ thư mục gốc repo:

```text
dataset/raw/iotid20/IoT Network Intrusion Dataset.csv
```

Chạy `python3 scripts/prepare_iotid20.py` để tạo lại processed và split. Lệnh ghi
đè kết quả đã sinh. File `archive (3)/cybersecurity_attacks.csv` không được sử dụng.

Trích dẫn: I. Ullah và Q. H. Mahmoud (2020), “A Scheme for Generating a Dataset
for Anomalous Activity Detection in IoT Networks”.
[DOI của paper](https://doi.org/10.1007/978-3-030-47358-7_52).
