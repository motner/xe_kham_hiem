# HƯỚNG DẪN THƯ MỤC MÃ NGUỒN PYTHON (`code_python/`)

Thư mục này chứa toàn bộ mã nguồn thuần Python (`*.py`) phục vụ hồ sơ nộp đề tài cuối kỳ môn **LTNCƯDTĐLĐK**, được phân tách rõ thành 02 lớp xử lý thông tin theo đúng yêu cầu Câu 2 và Câu 3 của đề bài.

---

## 1. Cấu trúc thư mục

```text
code_python/
├── low_level/                  # Lớp xử lý thông tin cấp thấp (Câu 2 — 9 tệp)
│   ├── config.py               # Cấu hình GPIO, thông số 4 bánh, PID, IMU, Scanner, LED
│   ├── motor.py                # Driver cầu H L298N (IN1/IN2 + PWM 1 kHz)
│   ├── encoder.py              # Ngắt cứng đọc xung encoder, lọc nhiễu < 4 ms & lọc bậc 1
│   ├── pid.py                  # Bộ điều khiển PID chống bão hòa tích phân
│   ├── wheel.py                # Ghép Motor + Encoder + PID, ramp, breakaway, chống kẹt
│   ├── imu.py                  # Giao tiếp I2C IMU GY-521 (MPU6050/6500), hiệu chuẩn & bù trôi
│   ├── scanner.py              # Điều khiển Servo SG90 + HC-SR04 quét 13 góc lọc trung vị
│   ├── led.py                  # Điều khiển 2 đèn LED trạng thái xanh/đỏ
│   └── boot_info.py            # Đọc thanh ghi phần cứng phát hiện sụt nguồn (brownout)
│
├── high_level/                 # Lớp xử lý thông tin cấp cao (Câu 3 — 8 tệp)
│   ├── odometry.py             # Ước lượng vị trí 2D (x, y, θ) kết hợp Encoder + Gyro
│   ├── astar_planner.py        # Bản đồ lưới 2D (OccupancyGrid2D) + tìm đường A* thuần Python
│   ├── nav.py                  # Máy trạng thái bám quỹ đạo tránh vật cản (turn→settle→drive)
│   ├── robot.py                # Điều phối 4 bánh, phối trộn vi sai, Heading Hold & an toàn
│   ├── main.py                 # Vòng lặp chính asyncio 20 Hz + khởi tạo hệ thống
│   ├── wifi.py                 # Kết nối Wi-Fi STA bất đồng bộ + tắt PM_NONE cho IRQ36/39
│   ├── web_server.py           # HTTP API điều khiển/giám sát + JsonBuffer 3 KB
│   └── http_transport.py       # Lớp socket HTTP non-blocking cô lập lỗi mạng
│
└── HUONG_DAN_CODE_PYTHON.md    # File hướng dẫn này
```

---

## 2. Việc cần làm / cách kiểm thử trên máy tính

### Kiểm thử thuật toán bản đồ 2D & tìm đường ngắn nhất A* (chạy trực tiếp bằng Python 3)
Mở terminal tại thư mục `code_python/` và chạy:

```bash
python high_level/astar_planner.py
```

Kết quả kỳ vọng:
```text
So o vat can goc: 15
Lo trinh A* tu (0.0, 1.5) ve (0.0, 0.0): [(-0.5, 0.8), (0.0, 0.0)]
KIEM THU A* THANH CONG!
```

### Lưu ý khi nạp code thực tế lên bo ESP32
- Thư mục `code_python/` được chia thành 2 thư mục con `low_level/` và `high_level/` để phục vụ **chấm điểm báo cáo cuối kỳ** (rõ ràng theo Câu 2 và Câu 3).
- Khi nạp thực tế lên ESP32-WROOM, vẫn sử dụng thư mục gốc `firmware/` (nơi tất cả các module `.py` nằm phẳng cùng thư mục `/` trên bo ESP32 để lệnh `import` hoạt động trực tiếp trên MicroPython).
- Không cần sửa gì thêm trong `code_python/` trước khi nén nộp; chỉ cần nén nguyên thư mục `code_python/` cùng với `BaoCao_CuoiKy_LTNC.docx` và `SoDo_LTNC.drawio`.
