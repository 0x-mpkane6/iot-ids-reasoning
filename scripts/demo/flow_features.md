# Hợp đồng extractor `lab-tcp-v1`

## Ngữ cảnh bổ sung cho RF lab

`lab_context.py` bổ sung `Recent_Connections`, `Recent_Dst_Ports`,
`Recent_Same_Port_Connections`: đếm kết nối mới/cổng đích phân biệt/kết nối tới
cùng cổng theo nguồn trong cửa sổ 3 giây. Chỉ tính SYN đầu không có ACK của
stream; retransmission không tăng số kết nối. Snapshot được chốt ở packet
cuối của flow, chỉ dùng những packet đã quan sát lúc đó; không nhìn packet
đến trong thời gian chờ đóng flow. Nhãn scenario không được truyền vào module.

RF lab v1 chỉ dùng 5 số đếm TCP (`Tot_Fwd_Pkts`, `Tot_Bwd_Pkts`,
`SYN_Flag_Cnt`, `RST_Flag_Cnt`, `ACK_Flag_Cnt`) và 3 feature ngữ cảnh trên.
Không dùng giá trị port/IP, timestamp tuyệt đối, duration, payload length hay
scenario. File `features.csv` vẫn giữ đủ 82 feature quan sát được để audit;
hash vector inference tính theo danh sách feature của model được chọn.

RF lab lưu hash của cả hai module extractor và từ chối chạy nếu hợp đồng
đổi. Tính tương thích lab train/runtime này **không** đồng nghĩa đã khôi phục
extractor IoTID20. Mô tả 79 feature lịch sử bên dưới vẫn áp dụng cho phần flow.

## Feature từng flow

Implementation: `flow_features.py`. Phạm vi: TCP/IPv4 được tshark giải mã, với
capture đầy đủ hai chiều trên mạng lab. Không hỗ trợ UDP/ICMP/ARP/IPv6 trong
demo này; không suy diễn feature TCP từ USB serial hay đọc feature từ dataset.

Đây là extractor thử nghiệm có định nghĩa riêng. **Chưa xác lập tương đương
bit hoặc công thức với build tạo IoTID20.** Tài liệu và code
[CICFlowMeter upstream](https://github.com/ahlashkari/CICFlowMeter) được tham
khảo về nhóm feature; không tuyên bố đây là bản port chính xác của upstream.

| Nhóm | Định nghĩa trong bản lab |
|---|---|
| Flow và chiều | Nhóm `tcp.stream` từ tshark; endpoint gói đầu là forward. Live xuất sau 2 giây không có gói, hoặc tại gói mới khi thời lượng đạt 120 giây; flush khi capture kết thúc. Một stream có thể có nhiều đoạn nếu nghỉ quá 2 giây. |
| Packet count | Mỗi frame quan sát được được tính đúng một lần, gồm cả retransmission/ACK/FIN/RST. Không cộng gói đầu hai lần. |
| Port/protocol | Port gói đầu, protocol=6 vì chỉ nhận TCP. |
| Length | TCP payload bytes `tcp.len`, không gồm Ethernet/IP/TCP header. Header lấy `tcp.hdr_len`. |
| Timing | Epoch được đổi bằng Decimal sang số nguyên microsecond. Duration=last−first; IAT là chênh timestamp liên tiếp theo flow/chiều. |
| Thống kê | Min/max/mean và sample standard deviation (`n−1`); variance cũng sample. Tập rỗng → 0, dưới 2 mẫu → std/variance=0. |
| Rate | Payload bytes hoặc số packet / duration theo giây. Duration=0 → rate=0 theo quy ước có ghi rõ. |
| Flags | Đếm packet có từng bit TCP; PSH/URG riêng theo chiều. `CWE_Flag_Count` ánh xạ bit CWR 0x80, không dùng URG. |
| Ratio/size | Down/Up=số gói backward/forward; packet size và segment size average là mean payload tương ứng. |
| Bulk | Chuỗi >=4 packet có payload cùng chiều, khoảng cách <=1s; payload chiều ngược kết thúc chuỗi. Bytes/bulk, packets/bulk, total bulk bytes / total bulk duration. Không có bulk → 0. |
| Subflow | Bắt đầu 1 subflow; thêm một khi khoảng cách gói liên tiếp >1s. Subflow totals là totals/chia số subflow, không làm tròn số nguyên. |
| Initial window | Giá trị raw `tcp.window_size_value` của packet đầu mỗi chiều; chưa thấy chiều ngược → −1. Không áp hệ số window scaling. |
| Active data/min segment | Số forward packet có payload >0; min TCP header length chiều forward. |
| Active/idle | Chia active span khi gap >5s. Idle stats từ các gap đó; active stats gồm cả đoạn cuối (kể cả 0). Live idle timeout 2s thường tách trước ngưỡng 5s, nên idle=0 là kết quả của policy này. |

Các lựa chọn flow timeout, hướng flow, packet-size average, sample statistics,
flags, bulk/subflow và cách chốt active có thể khác build IoTID20. Vì thế tất
cả dự đoán kèm `extractor_baseline_equivalence: unverified`. Không gọi vector
này là đầu vào đã được xác nhận tương thích baseline.

Trước inference, script kiểm tra schema gồm 79 feature flow + 3 feature ngữ cảnh,
lấy đúng thứ tự feature từ bundle và kiểm tra `model.feature_names_in_` nếu model
có thuộc tính đó. RF lab còn kiểm tra danh sách feature và hash source trong
hợp đồng training. Vector chuyển float32; NaN/Inf bị từ chối. Không có vòng lặp
lấp 0 cho feature chưa triển khai. Hash lưu trên bytes vector float32 thực sự
đưa vào model (79 phần tử cho baseline, 8 cho RF lab v1).

`verify_gateway_run.py` đọc lại PCAP độc lập bằng tshark, kiểm tra mỗi frame
được dùng đúng một lần, packet/payload/header totals, hash model/vector và
chạy lại RF để khớp probability/alert. Các unit test dùng flow có giá trị tính
bằng tay để kiểm tra timing, sample variance, flags CWR, bulk và idle. Các
kiểm tra này xác nhận hợp đồng lab và truy vết, không xác nhận tương thích
dataset hay hiệu quả phát hiện tấn công.
