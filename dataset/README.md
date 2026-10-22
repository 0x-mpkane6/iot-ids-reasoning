# Dữ liệu của đồ án

## `raw/`: dữ liệu gốc

Chứa các file tải từ nguồn dataset, chưa xử lý. Script chuẩn bị dữ liệu chỉ đọc
thư mục này và không ghi đè hay sửa nội dung. File IoTID20 được sử dụng là
`raw/iotid20/IoT Network Intrusion Dataset.csv`. File khác nằm cùng thư mục
không tự động được đưa vào quá trình xử lý.

## `processed/`: dữ liệu dùng để huấn luyện và đánh giá

`processed/iotid20/` chứa `train.csv`, `validation.csv`, `test.csv` và `report.json`.
Mỗi CSV có `row_id`, **79 feature** theo thứ tự trong `configs/iotid20.json`, và nhãn
`Cat`. Chỉ 79 feature được đưa vào model; `row_id` là metadata, `Cat` là target.

Đây là toàn bộ feature lưu lượng của CSV gốc, không dùng ranking UMF. Loại 7 cột
khỏi đầu vào: `Flow_ID`, `Src_IP`, `Dst_IP`, `Timestamp`, `Label`, `Cat`, `Sub_Cat`.
Ba cột nhãn sẽ làm lộ đáp án; định danh và thời điểm tuyệt đối có thể khiến model
học đặc điểm testbed/lịch tấn công. Giữ port, protocol, duration, IAT và idle vì
chúng mô tả traffic. Giữ cả cột hằng để không âm thầm chọn lọc feature; các cột
này được liệt kê trong báo cáo. Đây không phải bảo đảm loại hết mọi dạng leakage.

Nhãn gồm `Normal`, `DoS`, `Mirai`, `Scan`, `MITM ARP Spoofing`. Nhãn vẫn giữ dạng
chuỗi; bước train sẽ lưu mapping nhãn cùng model. IP, Flow_ID, Timestamp và các
cột nhãn khác không nằm trong đầu vào model; có thể truy ngược chúng trong raw.

Quy trình xử lý:

1. Chỉ bỏ bản ghi có tất cả giá trị cột CSV gốc giống nhau, giữ lần đầu xuất hiện.
2. Thay giá trị thiếu, không phải số, vô hạn hoặc vượt miền float32 trong feature bằng 0.
3. Chuyển giá trị sang float32 trước khi gom nhóm và xuất CSV. Gom các bản ghi có
   cùng vector 79 feature sau chuyển đổi thành một nhóm, khớp dtype model nhận.
4. Giữ toàn bộ nhóm trong một tập duy nhất. Nếu một nhóm có nhiều nhãn khác nhau,
   vẫn giữ mọi nhãn; không mặc định xem đó là nhãn sai.
5. Phân bổ nhóm lớn trước, cố gắng cân đối số mẫu từng lớp theo 80% train,
   10% validation, 10% test; dùng seed 42 để tái lập kết quả.

Tỷ lệ thực tế có thể lệch do không tách nhóm. Giống 79 feature không có nghĩa là
cùng flow, nên các flow khác nhau vẫn được giữ lại. Cách chia này ngăn vector
giống hệt nhau xuất hiện ở nhiều tập, nhưng chưa đảm bảo độc lập theo session
capture và chưa loại được sự tương đồng giữa các vector gần giống nhau.

Split đã được tạo lại cho bộ full79; không phải split UMF26 cũ. Các model và
metric đã lưu trước đây vẫn là kết quả của lần train cũ, không tự cập nhật.
Cần train/evaluate lại để báo cáo cho dataset mới. Khi so sánh bộ 26 và bộ 79,
dùng chung split mới và kiểm tra lại trùng vector theo bộ 26 vì phép bỏ cột có
thể làm các vector khác nhau trở thành giống nhau.

`report.json` ghi số mẫu trước/sau xử lý, số dòng trùng hoàn toàn bị bỏ, số nhóm
và số dòng có nhãn mâu thuẫn được giữ, kích thước nhóm lớn nhất, số giá trị thay
bằng 0, số mẫu từng nhãn trong từng tập, tỷ lệ thực tế, config và SHA-256 file gốc.
`raw_class_counts` là phân bố gốc; `retained_class_counts` là phân bố sau lọc;
`split_class_counts` là phân bố train/validation/test.

## `splits/`: danh sách dòng thuộc từng tập

`splits/iotid20/*_indices.csv` lưu `row_id` và `Cat` của mỗi tập. `row_id` bắt đầu
từ 0, đếm dòng dữ liệu của CSV gốc và không tính header. Ví dụ `row_id=123` là
bản ghi dữ liệu thứ 124. Danh sách này giúp truy vết mẫu và giữ nguyên cách chia
khi bổ sung feature hoặc train lại model. `report.json` ở đây là bản sao báo cáo
trong processed.

Nếu đổi bộ feature rồi chạy lại script, cách gom nhóm và split có thể thay đổi.
Muốn so sánh model trên cùng split, hãy tái sử dụng danh sách chỉ số đã lưu thay
vì chạy lại bước chia với config khác.

## Chạy lại

Thống kê độc lập các CSV processed hiện tại (không thay đổi dữ liệu):

```bash
python3 scripts/statistics_iotid20.py
```

Kết quả ghi vào `processed/iotid20/statistics.json`: số mẫu và phân bố nhãn từng
tập, thống kê feature (min/max/mean/std), giá trị thiếu/không hợp lệ, duplicate,
nhóm float32 trùng giữa các tập và nhãn mâu thuẫn. File này tách biệt với
`report.json` do bước prepare tạo. Thông tin raw trong statistics chỉ tham chiếu
báo cáo prepare, không phải một lần audit raw mới. Script chỉ cần Python stdlib.

Từ thư mục gốc repo:

```bash
python3 scripts/prepare_iotid20.py
```

Lệnh ghi đè các CSV và báo cáo đã tạo trong processed/splits; không sửa raw.
Các CSV giữ thứ tự dòng gốc, nên hãy shuffle mẫu/batch trong quá trình train nếu
thuật toán cần. Script không scale feature, chọn lại feature hoặc resample dữ liệu.
CSV raw không được đưa vào Git. README tải dữ liệu, CSV processed, danh sách
split và báo cáo được lưu trong repo.
