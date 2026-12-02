# GIẢI THÍCH KỸ THUẬT: TẠI SAO HỆ THỐNG LẠI THIẾT KẾ NHƯ THẾ?

Tài liệu này giải thích rõ **lý do đằng sau mọi quyết định về phần cứng, kiến trúc phần mềm và thuật toán** trong hai báo cáo Giữa kỳ & Cuối kỳ. Bạn đọc kỹ trước khi bảo vệ để tự tin trả lời mọi câu hỏi "Vì sao...?" của giảng viên.

---

## 1. Phần cứng & Đấu dây GPIO

### 1.1. Tại sao dùng 4 chân GPIO 34, 35, 36, 39 cho 4 cảm biến Encoder mà không dùng cho L298N?
- Trên chip **ESP32-WROOM**, các chân `GPIO34, 35, 36, 39` là **input-only** (chỉ đọc vào, không xuất được mức logic hay PWM).
- Nếu nối chân điều khiển L298N vào nhóm này thì không thể lái động cơ. Ngược lại, dùng 4 chân này cho 4 ngõ ra `OUT` của encoder vừa tận dụng tối đa chân vào, vừa để dành các chân output/PWM cho 2 module L298N (12 chân), Servo (1 chân), HC-SR04 (2 chân), I2C (2 chân) và LED (2 chân).

### 1.2. Tại sao phải dùng cầu chia áp 1 kΩ / 2 kΩ cho chân Echo của HC-SR04, còn chân Trigger thì không?
- Cảm biến siêu âm **HC-SR04** cấp nguồn **5 V**:
  - Chân **Trigger** là ngõ vào của HC-SR04: mức cao 3,3 V từ ESP32 đã đủ lớn hơn ngưỡng nhận mức cao ($V_{IH}$) của cảm biến nên nối trực tiếp được.
  - Chân **Echo** là ngõ ra **5 V** đưa ngược về ESP32. Trong khi đó GPIO của ESP32 chỉ chịu tối đa **3,3 V**; nối thẳng 5 V sẽ dễ làm hỏng chân `GPIO18` hoặc chết chip.
- Cầu chia áp gồm 1 điện trở `1 kΩ` nối tiếp từ Echo tới `GPIO18`, và 2 điện trở `1 kΩ` mắc nối tiếp (= `2 kΩ`) từ `GPIO18` xuống GND:
  $$V_{\text{GPIO18}} = 5 \times \frac{2}{1 + 2} \approx 3,33\text{ V}$$
  Đây là mức điện áp an toàn tuyệt đối cho ESP32.

### 1.3. Tại sao phải tắt Wi-Fi Power-Save (`PM_NONE`) khi dùng Encoder ở GPIO36 và GPIO39?
- Theo tài liệu kỹ thuật của **Espressif** (hãng sản xuất ESP32), trên dòng ESP32 classic, `GPIO36` và `GPIO39` dùng chung mạch nội với bộ điều khiển năng lượng khi Wi-Fi chuyển sang chế độ ngủ/tiết kiệm điện (hoặc khi bật ADC), dẫn tới **phát sinh ngắt giả (spurious interrupts)**.
- Vì vậy trong `wifi.py`, chương trình bắt buộc gọi `wlan.config(pm=wlan.PM_NONE)` và không dùng ADC, giúp tín hiệu encoder hoàn toàn sạch.

### 1.4. Tại sao LED đỏ nối GPIO12 phải đảm bảo ở mức LOW khi khởi động?
- `GPIO12` trên ESP32 là **strapping pin** (chân cấu hình điện áp Flash nội khi boot). Nếu lúc vừa cấp nguồn mà `GPIO12` bị kéo lên mức HIGH (3,3 V), ESP32 sẽ chọn sai điện áp Flash (1,8 V thay vì 3,3 V) và **không thể khởi động được**.
- Do đó, LED đỏ chỉ được đấu kiểu **tích cực mức cao** (`GPIO12 → R 220 Ω → cực dương LED → cực âm xuống GND`), đảm bảo khi chưa xuất lệnh thì `GPIO12` luôn ở mức thấp (LOW).

### 1.5. Tại sao phải tháo jumper ENA và ENB trên 2 module L298N?
- Mặc định trên mạch L298N có cắm sẵn jumper nối `ENA/ENB` lên mức 5 V (tức luôn bật 100% tốc độ, không điều tốc được).
- Muốn ESP32 điều khiển tốc độ bánh xe bằng xung PWM 1 kHz cho vòng PID, bắt buộc phải tháo 4 jumper `ENA/ENB` và nối 4 chân đó vào `GPIO14, 32, 22, 19`.

---

## 2. Lớp xử lý thông tin cấp thấp (Low-Level)

### 2.1. Tại sao trong hàm ngắt `_irq()` của Encoder không tính ngay RPM mà chỉ tăng biến đếm?
- Trong MicroPython, trình phục vụ ngắt cứng (ISR) **không được phép cấp phát bộ nhớ heap** (không dùng số thực `float`, không dùng `print()`, không chạy PID) và phải kết thúc cực nhanh để không bỏ lỡ xung tiếp theo hay làm treo Wi-Fi.
- Vì vậy `_irq()` chỉ làm đúng 2 việc bằng số nguyên: (1) loại xung nhiễu chổi than cách xung trước `< 4000 µs` (`< 4 ms`, tương ứng > 750 RPM trong khi motor TT thật chỉ ~200–300 RPM); (2) tăng `travel_count`.
- Việc tính RPM và lọc bậc một ($\tau = 0,10\text{ s}$) được thực hiện định kỳ mỗi `100 ms` trong `sample()`, có khóa ngắt (`disable_irq` / `enable_irq`) vài micro giây để đọc biến đếm an toàn.

### 2.2. Tại sao PID lại tính đạo hàm trên tín hiệu đo (Derivative on Measurement) và dùng Conditional Integration?
- **Đạo hàm trên tín hiệu đo** (`-(measured - prev_measured)/dt` thay vì `(error - prev_error)/dt`): Khi người dùng đột ngột đẩy joystick từ 0 lên 100 RPM, sai số `error` nhảy bậc thang làm đạo hàm trên `error` vọt lên rất lớn (**derivative kick**), gây giật động cơ và sụt áp. Lấy đạo hàm trên `measured` loại bỏ hoàn toàn xung giật này.
- **Chống bão hòa tích phân có điều kiện (Conditional Integration):** Khi bánh xe bị kẹt hoặc tải nặng, đầu ra PWM đã chạm trần `1.0` (100%). Nếu tiếp tục cộng dồn khâu tích phân `I`, giá trị `I` sẽ phình to quá mức (**integrator windup**), khiến khi hết tải xe bị vọt tốc độ rất lâu mới hồi lại. Chỉ cộng tích phân khi đầu ra chưa bão hòa theo cùng chiều sai số giúp xe đáp ứng gọn và ổn định.

### 2.3. Tại sao cần `BREAKAWAY_DUTY` (bù ma sát tĩnh) và chờ đảo chiều `400 ms`?
- **Bù ma sát tĩnh (`BREAKAWAY_DUTY = 0.35`):** Động cơ giảm tốc nhựa có ma sát tĩnh lớn; ở lệnh tốc độ thấp, khâu tích phân PID tăng chậm khiến bánh đứng yên quá lâu và dễ bị báo lỗi kẹt giả (`encoder_or_stall`). Nếu bánh đứng yên quá `300 ms` mà vẫn có mục tiêu RPM, phần mềm chủ động đẩy duty tối thiểu từ `35%` tăng dần để bánh vượt ma sát tĩnh rồi trả về cho PID điều tiết.
- **Chờ đảo chiều (`400 ms` & `RPM ≤ 5`):** Đảo cực điện áp đột ngột khi bánh đang quay nhanh sẽ tạo dòng ngược rất lớn, gây sốc cơ khí hộp số nhựa, nóng IC L298N và sụt áp làm ESP32 reset (brownout).

### 2.4. Tại sao cảm biến siêu âm HC-SR04 phải đo 3 lần lấy trung vị (`robust_cm`)?
- HC-SR04 hoạt động bằng sóng âm 40 kHz nên rất dễ bị nhiễu do phản xạ xiên, mặt mềm hấp thụ âm hoặc tiếng vọng cũ từ lần đo trước.
- Đo 3 mẫu cách nhau `50 ms` (đủ để tiếng vọng cũ tắt hẳn ở tầm đo `≤ 1,5 m`) rồi lấy **trung vị** (chỉ nhận khi có ít nhất 2/3 mẫu hợp lệ và 2 mẫu không lệch quá `10 cm`) giúp loại bỏ hầu hết các điểm rác trên bản đồ 2D.

### 2.5. Tại sao lại có `boot_info.py` đọc thanh ghi phần cứng `0x3FF48034`?
- Khi 4 động cơ khởi động đồng thời lúc pin yếu, điện áp tụt nhanh khiến ESP32 tự reset (**Brownout Reset**). Trên MicroPython, `machine.reset_cause()` thường gộp chung `BROWNOUT` với `PWRON_RESET` (bật nguồn bình thường).
- Đọc trực tiếp thanh ghi `RTC_CNTL_RESET_STATE_REG` (`0x3FF48034`) giúp phân biệt chính xác sụt nguồn với bật công tắc bình thường, từ đó hiển thị cảnh báo đỏ trên web để người dùng biết cần sạc pin.

---

## 3. Lớp xử lý thông tin cấp cao (High-Level)

### 3.1. Tại sao tách phần mềm thành 2 lớp: Cấp thấp (`low_level/`) và Cấp cao (`high_level/`)?
- **Đúng chuẩn kiến trúc phần mềm Cơ điện tử (và yêu cầu Câu 2, Câu 3 đề cuối kỳ):**
  - **Lớp cấp thấp** phụ thuộc phần cứng (GPIO, PWM, I2C, ngắt cứng) và chạy theo thời gian thực chặt.
  - **Lớp cấp cao** xử lý bài toán logic/trí tuệ (Odometry, Bản đồ 2D, A*, Navigator, Web API) hoàn toàn độc lập với chân phần cứng.
- Lợi ích lớn nhất: có thể **kiểm thử đơn vị (unit test)** toàn bộ thuật toán PID, Gyro, Scanner, Odometry, A*, Navigator trên máy tính bằng Python chuẩn mà không cần cắm bo ESP32.

### 3.2. Tại sao Odometry lấy quãng đường từ Encoder nhưng lại lấy góc quay từ IMU (Gyro Z)?
- Xe 4 bánh vi sai (**skid-steer**) khi rẽ hoặc xoay tại chỗ bị **trượt ngang rất mạnh** giữa lốp và mặt sàn. Nếu tính góc quay từ chênh lệch encoder trái/phải theo công thức xe 2 bánh vi sai cổ điển thì sai số góc có thể lên tới 30–50% chỉ sau một cú xoay 90°.
- Ngược lại, **con quay hồi chuyển Gyro Z** đo trực tiếp vận tốc góc thực của thân xe nên không bị ảnh hưởng bởi trượt bánh. Kết hợp **Encoder (đo quãng đường)** + **Gyro (đo góc)** cho bản đồ 2D chính xác hơn rất nhiều.

### 3.3. Tại sao thuật toán tìm đường A* phải có thêm "Phồng biên vật cản" và "Rút gọn điểm ngoặt (Line-of-Sight)"?
- **Phồng biên vật cản (`inflated_obstacles`, bán kính `0,16 m`):** Thuật toán A* coi robot như một điểm kích thước 0. Nếu không phồng biên tường thêm một khoảng bằng bán kính thân xe + biên an toàn, đường đi ngắn nhất sẽ bám sát mép tường khiến thân xe bị va quệt.
- **Rút gọn điểm ngoặt (`simplify_path`):** Đường đi thô của A* trên lưới ô vuông 5 cm gồm hàng chục ô bậc thang. Rút gọn bằng kiểm tra tầm nhìn thẳng (Bresenham Line-of-Sight) gộp các đoạn thẳng liên tiếp lại còn rất ít **waypoints** (ví dụ chỉ 2–5 điểm), giúp `Navigator` ít phải dừng xoay tại chỗ và chạy mượt hơn.

### 3.4. Tại sao `Navigator` phải chia 3 pha `turn → settle → drive` và có hệ số bù đà (`RETURN_TURN_LEAD_S = 0,12 s`)?
- Nếu vừa xoay vừa chạy thẳng ngay hoặc dừng xoay đúng lúc góc đạt `0°`, quán tính bánh xe sẽ làm xe quay lố qua góc đích rồi lắc qua lắc lại (dao động).
- Cắt lệnh xoay sớm một góc bằng `|ω| × 0,12 s`, sau đó dừng hẳn `0,3 s` ở pha `settle` để hết quán tính rồi mới đo lại góc giúp xe căn hướng rất chuẩn trước khi chạy thẳng ở pha `drive`.

### 3.5. Tại sao Web Server phải dùng socket non-blocking (`http_transport.py`) và `JsonBuffer` 3 KB?
- **Socket non-blocking:** Trên MicroPython, lỗi mạng `EIO` từ một trình duyệt ngắt kết nối đột ngột có thể làm sập vòng lặp `asyncio` chung nếu dùng stream mặc định. Tự quản lý socket non-blocking cô lập lỗi trong từng kết nối, giữ cho vòng điều khiển PID 20 Hz vẫn chạy ổn định.
- **`JsonBuffer` 3 KB & Stream HTML từng khối 1 KB:** ESP32 có RAM hạn chế và dễ bị phân mảnh heap khi tạo chuỗi JSON/HTML lớn liên tục (dẫn đến treo Wi-Fi). Cấp phát sẵn 1 bộ đệm cố định `3072 byte` và đọc/gửi HTML từng khối 1 KB giúp hệ thống chạy lâu dài mà không bị thiếu RAM.
