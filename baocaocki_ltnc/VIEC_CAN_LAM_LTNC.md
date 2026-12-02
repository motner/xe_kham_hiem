# DANH SÁCH VIỆC CẦN LÀM — MÔN LẬP TRÌNH NÂNG CAO (GIỮA KỲ & CUỐI KỲ)

File này tổng hợp toàn bộ những việc **bạn cần kiểm tra và hoàn thiện thủ công** trước khi nộp bài cho giảng viên.

---

## PHẦN A. BÀI TẬP GIỮA KỲ (`BaoCao_GiuaKy_LTNC.docx`)

- **Giảng viên nhận bài:** Thầy Lê Duy Minh (`leduyminh@vnu.edu.vn`)
- **Hạn nộp:** Trước ngày bảo vệ **02 ngày** (nộp cả báo cáo + code chương trình).

### Checklist cần làm trước khi gửi:
- [ ] **1. Điền thông tin cá nhân/nhóm** trong `BaoCao_GiuaKy_LTNC.docx`:
  - Trang bìa: thay `<Họ và tên sinh viên / Nhóm thực hiện>`, `<Mã sinh viên — Lớp>`, `<Ghi đúng tên ngành đào tạo>`.
  - Trang Lời cam đoan: điền ngày tháng và thay `<Họ và tên sinh viên>`.
- [ ] **2. Cập nhật Mục lục tự động trong Microsoft Word:**
  - Mở `BaoCao_GiuaKy_LTNC.docx` bằng Word → cuộn tới trang **MỤC LỤC**.
  - Nhấn chuột phải vào vùng mục lục → chọn **Update Field** → **Update entire table** → **OK**.
  - Lưu file (`Ctrl + S`).
- [ ] **3. Kiểm tra lại phần cứng thực tế trước buổi bảo vệ:**
  - Kê bánh xe khỏi mặt đất, cấp nguồn, kết nối Wi-Fi `Phong tang 2` và kiểm tra 4 bánh quay đúng chiều, LED xanh sáng khi sẵn sàng, LED đỏ bật khi đưa tay trước HC-SR04 `< 30 cm`.
  - Đọc kỹ **Phụ lục B** trong `BaoCao_GiuaKy_LTNC.docx` và file `GIAI_THICH_KY_THUAT_VA_BAO_VE.md` để nắm chắc câu trả lời khi giảng viên hỏi.
- [ ] **4. Gửi email tới `leduyminh@vnu.edu.vn`:**
  - Đính kèm `BaoCao_GiuaKy_LTNC.docx` và thư mục code `firmware/` (hoặc `code_python/`).

---

## PHẦN B. ĐỀ TÀI CUỐI KỲ (`BaoCao_CuoiKy_LTNC.docx`)

- **Email nhận bài:** `dtthang.mechatronics@gmail.com`
- **Hạn nộp:** Trước ngày **11/12/2026**.
- **Chủ đề đã chọn:** Chủ đề 3 — *Hệ thống robot tự hành 4 bánh thực hiện chức năng chuyển động tránh vật cản và tìm đường đi trên bản đồ 2D*.

### Checklist cần làm trước khi nén & gửi:
- [ ] **1. Điền thông tin nhóm** trong `BaoCao_CuoiKy_LTNC.docx`:
  - Trang bìa: thay `<Họ và tên sinh viên / Nhóm thực hiện>`, `<Mã sinh viên — Mã lớp>`, `<Ghi đúng tên ngành đào tạo>`, `<Họ tên giảng viên>` (TS. Đặng Thế Thắng nếu đúng thầy phụ trách lớp bạn).
  - Trang Lời cam đoan: điền ngày tháng và thay `<Họ và tên sinh viên nhóm trưởng>`.
  - Kiểm tra **Bảng 1.1** (phân chia 4 nội dung): nếu nhóm bạn có 2, 3 hoặc 5 người thì ghi thêm tên thành viên phụ trách từng nội dung cho khớp.
- [ ] **2. Cập nhật Mục lục tự động trong Word:**
  - Mở `BaoCao_CuoiKy_LTNC.docx` → chuột phải vào **MỤC LỤC** → **Update Field** → **Update entire table** → Lưu (`Ctrl + S`).
- [ ] **3. Kiểm tra tệp sơ đồ `SoDo_LTNC.drawio` (bắt buộc):**
  - Mở thử `SoDo_LTNC.drawio` bằng [diagrams.net](https://app.diagrams.net) hoặc ứng dụng draw.io Desktop.
  - Kiểm tra đủ 3 tab ở thanh dưới cùng: `Cau1_KienTruc_XuongCa`, `Cau2_XuLy_CapThap`, `Cau3_XuLy_CapCao`.
- [ ] **4. Kiểm tra chạy thử code Python (`code_python/`):**
  - Mở terminal tại thư mục `baocaocki_ltnc/code_python/` và chạy:
    ```bash
    python high_level/astar_planner.py
    ```
  - Thấy dòng `KIEM THU A* THANH CONG!` là đạt.
- [ ] **5. (Khuyến khích — được cộng điểm) Chụp ảnh / quay video xe thật:**
  - Chụp 2–3 ảnh rõ nét mô hình xe 4 bánh ESP32 (mạch L298N, encoder, IMU, HC-SR04 + SG90, 2 LED) và 1 video ngắn (~20–30 giây) xe chạy điều khiển web / báo LED đỏ khi gặp vật cản.
  - Đặt vào 1 thư mục con ví dụ `san_pham_thuc_te/` để nén nộp kèm.
- [ ] **6. Nén hồ sơ đúng quy định đặt tên:**
  - Chọn các mục cần nộp cho cuối kỳ:
    1. `BaoCao_CuoiKy_LTNC.docx` (bắt buộc)
    2. `SoDo_LTNC.drawio` (bắt buộc)
    3. Thư mục `code_python/` (bắt buộc)
    4. *(Tùy chọn)* Thư mục `san_pham_thuc_te/` (ảnh/video xe thật)
  - Nén thành **1 file `.zip` duy nhất** với đúng định dạng tên yêu cầu:
    ```text
    ho_ten_sinh_vien_nhom_truong_ma_sv_ma_lop_LTNCUDTDLDK.zip
    ```
    *(Ví dụ: `Nguyen_Van_A_22021234_QH2022_LTNCUDTDLDK.zip`)*
  - **Lưu ý:** Không nén nhầm file `BaoCao_GiuaKy_LTNC.docx` vào gói nộp cuối kỳ!
- [ ] **7. Gửi email tới `dtthang.mechatronics@gmail.com` trước ngày 11/12/2026.**
