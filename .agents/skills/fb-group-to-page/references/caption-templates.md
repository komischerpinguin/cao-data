# Tài liệu tham khảo: Định dạng Caption, Album & Lên lịch

## 1. Mẫu ghi nguồn chuẩn & Làm sạch caption

Cấu trúc bắt buộc ở cuối mọi bài viết (chỉ ghi tên chủ bài, không kèm tên Group):

```text
Nguồn: <Tên tác giả>
```

> **Quy chuẩn xóa hashtag:** Tự động xóa toàn bộ hashtag (`#...`, ví dụ `#chóxấuviệtnam6`, `#fyp`) khỏi nội dung bài viết, chỉ giữ nguyên phần chữ caption gốc.

### Ví dụ 1: Bài có caption đầy đủ và tên tác giả
Caption gốc trong Group:
```text
Chiều thu Hà Nội nắng vàng ươm, đi ngang hồ Tây chụp vội vài tấm kỷ niệm.
#hanoi #chupanh
```
Sau khi chuẩn hóa:
```text
Chiều thu Hà Nội nắng vàng ươm, đi ngang hồ Tây chụp vội vài tấm kỷ niệm.

Nguồn: Nguyễn Văn A
```

### Ví dụ 2: Bài đăng ẩn danh
Khi bài viết trên Group hiển thị tên là *Thành viên ẩn danh* (hoặc *Anonymous participant* / *Anonymous member*):
```text
Góc làm việc nhỏ nhưng đủ cảm hứng cho cả tuần mới.

Nguồn: Thành viên ẩn danh
```

### Ví dụ 3: Bài chỉ có ảnh (không có chữ caption hoặc chỉ có hashtag)
```text
Nguồn: Trần Minh B
```

---

## 2. Xử lý các dạng hiển thị lượt cảm xúc trên Facebook

Khi đọc tổng cảm xúc của bài viết trên giao diện Facebook (tiếng Việt hoặc tiếng Anh), cần quy đổi chính xác về số nguyên để so sánh với ngưỡng `>= 200`:

| Chuỗi hiển thị trên Facebook | Giá trị quy đổi | Đạt ngưỡng (>= 200)? |
| :--- | :--- | :--- |
| `200` | `200` | Đạt |
| `199` | `199` | Không đạt |
| `1,2K` hoặc `1.2K` | `1200` | Đạt |
| `1,2 nghìn` | `1200` | Đạt |
| `3.450` hoặc `3,450` | `3450` | Đạt |
| `1,5 triệu` | `1500000` | Đạt |
| `Bạn và 204 người khác` | `205` | Đạt |
| `Bạn, Minh và 198 người khác` | `200` | Đạt |
| `You and 199 others` | `200` | Đạt |

> Dùng lệnh `python .agents/skills/fb-group-to-page/scripts/fb_workflow.py parse-reactions "<chuỗi>"` để kiểm tra tự động khi không chắc chắn.

### Bậc ưu tiên chọn bài theo cảm xúc

| Thứ tự ưu tiên | Tên bậc (`reaction_tiers`) | Khoảng cảm xúc | Thứ tự sắp xếp trong bậc |
| :--- | :--- | :--- | :--- |
| **Ưu tiên 1** | `tier_1_5000_plus` | `>= 5.000` | Giảm dần theo cảm xúc |
| **Ưu tiên 2** | `tier_2_1000_to_5000` | `1.000 – 4.999` | Giảm dần theo cảm xúc (chỉ lấy khi hết Ưu tiên 1) |
| **Ưu tiên 3** | `tier_3_200_to_1000` | `200 – 999` | Giảm dần theo cảm xúc (chỉ lấy khi hết Ưu tiên 1 & 2) |
| Loại | — | `< 200` | Bị từ chối |

---

## 3. Checklist trích xuất & Xử lý trọn bộ Album ảnh

Nhiều bài viết trên Facebook có từ 5 ảnh trở lên sẽ hiển thị lưới ảnh kèm lớp phủ `+N` ở ô cuối cùng trên bảng tin. **Tuyệt đối không** chỉ tải các ảnh thumbnail nhìn thấy ngoài feed.

1. Mở trực tiếp permalink của bài viết hoặc bấm vào ảnh đầu tiên để vào chế độ xem ảnh (Photo Theater).
2. Quan sát tổng số ảnh trong album và bấm mũi tên chuyển ảnh (`Next`) lần lượt từ ảnh đầu tiên đến ảnh cuối cùng.
3. Tải ảnh ở độ phân giải cao nhất (tránh ảnh preview mờ hoặc kích thước nhỏ) và đặt tên có số thứ tự tăng dần (`raw_01.jpg`, `raw_02.jpg`, ...).
4. Kiểm tra lại số lượng ảnh đã tải phải khớp hoàn toàn với tổng số ảnh của album gốc trước khi chạy `fb_workflow.py prepare`.
5. **Quy chuẩn xử lý ảnh tự động (`image_processing` trong `config/sources.json`):**
   - **Cắt gọn 90% (`crop_scale: 0.9`):** Center-crop mỗi ảnh còn 90% chiều rộng và 90% chiều cao so với ảnh gốc (cắt đều 5% mỗi cạnh, giữ nguyên tỷ lệ khung hình).
   - **Lật ngang trái ↔ phải (`flip_horizontal: true`):** Lật gương theo chiều ngang (trái sang phải / phải sang trái), tuyệt đối **không** lật ngược trên-dưới.
   - Ảnh gốc luôn được giữ nguyên trong `raw_images/`, ảnh đã xử lý được lưu tại `images/01.jpg`, `02.jpg`, ... để đăng lên Fanpage.

---

## 4. Lưu ý khi lên lịch trên Meta Business Suite

- **Đường dẫn trình soạn thảo:** `https://business.facebook.com/latest/composer?asset_id=61597297824260`
- **Múi giờ chuẩn:** `Asia/Ho_Chi_Minh` (`UTC+07:00`).
- **Thời gian chờ tối thiểu:** Meta Business Suite yêu cầu thời điểm lên lịch phải cách thời điểm hiện tại ít nhất khoảng 20–30 phút (`min_lead_minutes: 30` trong `config/sources.json`).
- **Tải ảnh qua Browser Subagent:**
  - Browser Subagent chạy trong sandbox và chỉ nhận upload tệp từ thư mục `<Artifact Directory Path>/browser_sandbox/uploads/` bằng **tên tệp đơn (single-segment filename)**, không truyền đường dẫn lồng thư mục.
  - Thư mục `uploads/` sẽ tự động bị xóa khi subagent kết thúc lượt hoặc chuyển sang domain khác. Vì vậy, **ngay trước khi lên lịch từng bài** (hoặc mỗi lượt quay lại Meta Business Suite), phải chạy `fb_workflow.py stage-uploads` để copy bộ ảnh của bài đó vào `browser_sandbox/uploads/`.
- **Kiểm tra trước khi bấm Lên lịch:**
  - Đúng Fanpage (`61597297824260`).
  - Đủ toàn bộ ảnh trong album và đúng thứ tự.
  - Toàn bộ caption + dòng `Nguồn: ...` hiển thị nguyên vẹn trong khung xem trước.
  - Đã bật tùy chọn **Lên lịch (Schedule)** và chọn đúng ngày/giờ theo `next-slots`.
