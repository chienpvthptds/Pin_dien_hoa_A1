# Hướng dẫn cho Học sinh làm bài Online – Hoạt động 4: Pin điện hóa

Ứng dụng gồm **2 giao diện tách biệt**:
- **Trang Học sinh (`/`):** Chỉ có đề bài và đồng hồ, **không có đáp án** trong mã nguồn trang. Yêu cầu nhập **Họ tên + Lớp**, hỗ trợ chọn *Cơ bản (Phần I–III)* hoặc *Nâng cao ★ (Phần I–IV)*, tự nộp bài khi hết giờ.
- **Trang Giáo viên (`/teacher`):** Mã PIN mặc định **`2026`**. Hiển thị mã QR chiếu bảng, link tham gia, bảng điểm trực tiếp (tự cập nhật 3 giây/lần), biểu đồ thống kê câu hay sai, nút Mở/Đóng phòng thi, Ẩn/Hiện đáp án, tab *Chữa bài chiếu bảng* và xuất **Excel (.xlsx) / CSV**.

---

## Cách 1: Chạy ngay trên lớp qua Wi-Fi / Phát điểm truy cập từ laptop (Không cần Internet)

1. Kết nối laptop giáo viên và điện thoại/máy tính bảng học sinh vào **cùng một mạng Wi-Fi** (hoặc bật **Mobile Hotspot** trên laptop Windows cho cả lớp bắt).
2. Mở thư mục `quiz_online\` và nháy đúp vào file **`START_SERVER.bat`**.
   - Nếu Windows Defender Firewall hỏi quyền truy cập mạng cho Python, chọn **Allow access** (cả Private & Public).
3. Trình duyệt sẽ tự mở **`http://127.0.0.1:5000/teacher`**.
4. Nhập PIN **`2026`** → Bấm **"Phóng to QR"** để chiếu mã QR lên tivi/máy chiếu cho học sinh quét vào làm bài ngay.
5. Cuối hoạt động 4, bấm **"📊 Xuất Excel (.xlsx)"** để lưu bảng điểm lớp. Nếu dạy nhiều lớp liên tiếp, nhớ xuất Excel trước rồi bấm **"🗑 Xóa bảng điểm lớp"** để bắt đầu lớp mới.

---

## Cách 2: Đưa lên Internet miễn phí 24/7 (Render.com) để HS làm ở nhà hoặc dùng 4G

1. Tạo một repository mới trên **GitHub** (ví dụ `pin-dien-hoa-hd4`), tải toàn bộ nội dung thư mục `quiz_online/` lên repository đó (`app.py`, `quiz_bank.py`, `qr_svg.py`, `templates/`, `requirements.txt`, `Procfile`, `render.yaml`).
2. Đăng nhập [render.com](https://render.com) bằng tài khoản GitHub → chọn **New + → Blueprint** (hoặc **Web Service**) → chọn repository vừa tạo.
3. Render sẽ tự đọc `render.yaml` và triển khai miễn phí. (Có thể đổi giá trị biến môi trường `TEACHER_PIN` từ `2026` sang mã PIN riêng của thầy/cô).
4. Sau khoảng 2 phút, Render cấp đường dẫn dạng `https://pin-dien-hoa-hd4-quiz.onrender.com`.
   - Học sinh vào đúng link đó (hoặc quét mã QR tự động sinh trên trang `/teacher` của link Render).
   - Giáo viên vào `https://<ten-app>.onrender.com/teacher` để quản lí và xuất Excel như bình thường.

> **Lưu ý khi dùng gói Free trên Render:** Dữ liệu lưu tạm trên `/tmp/quiz_data.db` có thể bị reset nếu server ngủ lâu không có truy cập, vì vậy sau mỗi buổi dạy/kiểm tra thầy/cô nhớ bấm **Xuất Excel (.xlsx)** về máy để lưu trữ lâu dài.
