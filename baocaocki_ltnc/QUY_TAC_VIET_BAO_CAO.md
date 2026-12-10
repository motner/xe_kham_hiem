# QUY TẮC VIẾT & CHỈNH SỬA BÁO CÁO (LƯU Ý CỐ ĐỊNH)

File này tổng hợp toàn bộ các quy tắc bắt buộc khi soạn thảo hoặc chỉnh sửa các file báo cáo Word (`.docx`) trong dự án `xe_kham_hiem`. Những lần sau chỉ cần nhắc **"áp dụng đúng `QUY_TAC_VIET_BAO_CAO.md`"** là tự động tuân thủ đầy đủ, không cần dặn lại.

---

## 1. Bảo toàn file hiện có (BẮT BUỘC)
- **Luôn chỉnh sửa trực tiếp trên file `.docx` hiện có (in-place)**, tuyệt đối **không** chạy script tạo mới đè lên file đã có vì sẽ làm mất logo UET, ảnh chụp thực tế, bảng biểu, style tùy chỉnh (`Chu thich Hinh`, `Chu thich Bang`) và các trường mục lục tự động (`TOC Field`) mà nhóm đã chỉnh sửa thủ công.
- Trước khi chạy script sửa in-place, luôn sao lưu một bản dự phòng tạm.

## 2. Văn phong & Dấu ngoặc đơn `(...)`
- **KHÔNG chèn tên hàm, tên biến, tên lớp, tên tệp `.py` hoặc cờ dòng lệnh vào trong ngoặc đơn `(...)` ở văn xuôi, tiêu đề mục hay chú thích hình/bảng** (ví dụ: không viết `(validate_hardware)`, `(pid.py)`, `(encoder.py)`, `(PM_NONE)`, `(look_ahead)`, `(return_blocked)`, `(gc.collect())`, `(tham số --conf)`, `(diameter_mm = 65)`...).
- Nguyên tắc: người đọc báo cáo đọc nội dung kỹ thuật, không đọc mã nguồn song song — diễn đạt trực tiếp bằng tiếng Việt tự nhiên (ví dụ: *"kiểm tra xung đột phần cứng lúc khởi động"*, *"tắt chế độ tiết kiệm điện Wi-Fi"*, *"khóa servo nhìn thẳng"*).
- **Chỉ giữ lại `(...)`** cho các thông tin thật sự cần thiết: chữ viết tắt kỹ thuật lần đầu xuất hiện như `(AMR)`, `(PID)`, `(ICR)`, đơn vị/thông số đo như `(50 ms)`, `(20 Hz)`, `(±90 RPM)`, `(conf = 0,958)`, hoặc số đánh dấu câu/mục như `(1)`, `(2)`, `(3.1)`.
- Các khối mã nguồn trong bảng code (nếu có) thì giữ nguyên cú pháp Python.

## 3. Công thức & Phương trình toán học (Word OMML / UnicodeMath)
- **Mọi phương trình, biểu thức toán học phải trình bày bằng Word Equation chuẩn (OMML `<m:oMath>` / `<m:oMathPara>`, tương thích trực tiếp UnicodeMath / Equation Editor trong Microsoft Word)** — phông `Cambria Math`, phân số đúng tầng, chỉ số dưới/trên chuẩn, căn bậc hai chuẩn.
- **Tuyệt đối KHÔNG viết phương trình kiểu chữ rời rạc** trong văn bản thường (như `v_R = r * w_R`, `dx/dt = V * cos(phi)`, `e_V = sqrt((x_t - x)^2 + (y_t - y)^2)`, `corr = -(150 * err_theta + 20 * w_z)`).

## 4. Quy chuẩn trình bày UET & Trang bìa
- **Khổ giấy & Căn lề:** A4 (`21 × 29,7 cm`), lề trên `2,5 cm`, lề dưới `3,0 cm`, lề trái `3,0 cm`, lề phải `2,0 cm`.
- **Phông chữ & Đoạn văn:** Times New Roman, cỡ chữ nội dung `13pt`, giãn dòng `1,3 lines`, khoảng cách sau đoạn `6pt`, thụt đầu dòng `1,0 cm`, căn đều hai bên.
- **Trang bìa:** Chỉ dùng **01 trang bìa duy nhất** (không tạo 2 trang bìa trùng nhau), có khung viền đôi và logo UET.
- **Thông tin nhóm (2 sinh viên):**
  - `1. Hoàng Minh Trí — MSV: 24021205`
  - `2. Hoàng Phước Sang — MSV: 24021193`
  - `Lớp: K69-M-MT3` | `Ngành: Công nghệ kỹ thuật & Cơ-điện tử`
- **Thông tin giảng viên:** Ghi `Giảng viên:` (không ghi "Giảng viên hướng dẫn") và căn **thẳng hàng dọc** bằng bảng 2 cột không viền:
  ```text
  Giảng viên:   Đỗ Trần Thắng
                Lê Duy Minh
                Trần Khắc Đệ
  ```
- **Không tự thêm Phụ lục** khi đề bài không yêu cầu.

## 5. Cập nhật Mục lục, Danh mục hình & Danh mục bảng trong Word
- Chú thích hình gán Style `Chu thich Hinh`; chú thích bảng gán Style `Chu thich Bang`.
- Sau khi sửa xong báo cáo, mở bằng Microsoft Word → nhấn **`Ctrl + A`** → nhấn **`F9`** (hoặc **`Fn + F9`**) → chọn **Update entire table** để cập nhật đồng bộ cả Mục lục, Danh mục hình vẽ và Danh mục bảng biểu.

## 6. Quy tắc Git / Push lên GitHub
- Khi commit/push, **tuyệt đối bỏ qua** các file tạm của Word (`~$*.docx`, `~WRL*.tmp`).
- Luôn kiểm tra `git status --short` trước khi `git add`, chỉ stage đúng các file cần thiết rồi `commit` và `push origin main`.
