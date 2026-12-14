# Quy trình Tự động Thu thập & Lên lịch Bài Ảnh Facebook Group -> Fanpage

Dự án đóng gói quy tắc vận hành (`AGENTS.md`), skill Antigravity (`fb-group-to-page`), cấu hình nguồn và công cụ CLI Python hỗ trợ thu thập bài ảnh (ảnh đơn hoặc trọn bộ album) từ Facebook Group và lên lịch đăng lên Fanpage qua Meta Business Suite.

## Chức năng chính

- **Lọc bài ảnh theo 3 bậc ưu tiên cảm xúc:**
  1. **Ưu tiên 1:** `>= 5.000` cảm xúc
  2. **Ưu tiên 2:** `1.000 – 4.999` cảm xúc
  3. **Ưu tiên 3:** `200 – 999` cảm xúc
  - Trong từng bậc, sắp xếp giảm dần theo tổng lượt cảm xúc; bỏ qua bài dưới `200`, video/Reels, bài chỉ chữ/link/poll, bài ghim, bài bán hàng hoặc bài có từ khóa cấm reup.
- **Xử lý ảnh tự động:** Giữ bản gốc trong `raw_images/`, tự động cắt trung tâm còn `90%` (`crop_scale: 0.9`) và lật ngang trái ↔ phải (`flip_horizontal: true`, không lật ngược trên-dưới) xuất ra `images/`.
- **Chuẩn hóa caption & ghi nguồn:** Xóa nhãn giao diện thừa (`Xem thêm`, `See more`, ...), xóa toàn bộ hashtag (`#...`), giữ nguyên nội dung gốc và tự động gắn dòng `Nguồn: <Tên tác giả>` (hoặc `Thành viên ẩn danh`).
- **Tính khung giờ & chống trùng lặp:** Tính toán lịch đăng theo múi giờ `Asia/Ho_Chi_Minh` và lưu trạng thái vào `data/history.json`.

## Cấu trúc thư mục

```text
.
├── AGENTS.md                                      # Quy chuẩn lọc bài, caption, ảnh và an toàn tài khoản
├── README.md                                      # Tài liệu hướng dẫn dự án
├── install.bat                                    # Trình cài đặt nhanh môi trường trên Windows
├── requirements.txt                               # Thư viện Python cần thiết
├── .gitignore                                     # Loại trừ cache Python và tệp media nháp nặng
├── config/
│   └── sources.json                               # Cấu hình Group nguồn, Fanpage đích, lịch đăng, xử lý ảnh
├── data/
│   ├── history.json                               # Lịch sử các bài đã xử lý (scheduled / skipped / failed)
│   └── drafts/
│       └── .gitkeep                               # Thư mục lưu bài nháp & ảnh khi chạy thực tế (đã gitignore)
└── .agents/
    └── skills/
        └── fb-group-to-page/
            ├── SKILL.md                           # Quy trình từng bước cho Antigravity
            ├── references/
            │   └── caption-templates.md           # Mẫu caption, quy đổi cảm xúc và checklist album
            └── scripts/
                └── fb_workflow.py                 # CLI Python xử lý dữ liệu, ảnh và lịch đăng
```

## Cài đặt môi trường

Yêu cầu **Python 3.10+**:

- **Cách 1 (Khuyên dùng - Windows):** Nhấp đúp vào tệp `install.bat` (hoặc chạy `install.bat` trong terminal) để tự động kiểm tra Python, cài đặt thư viện từ `requirements.txt`, khởi tạo thư mục/tệp dữ liệu cần thiết và xác minh `fb_workflow.py`.
- **Cách 2 (Thủ công):**

```bash
python -m pip install -r requirements.txt
```

## Cấu hình (`config/sources.json`)

- `groups`: Danh sách Group Facebook nguồn (`id`, `name`, `url`, `min_reactions`, `enabled`).
- `target_page`: Thông tin Fanpage đích (`id`, `name`, `url`, `business_suite_asset_id`, `business_suite_composer_url`).
- `reaction_tiers`: Ngưỡng phân bậc ưu tiên cảm xúc.
- `schedule`: Múi giờ (`timezone`), khung giờ cố định mỗi ngày (`daily_slots`), khoảng cách tối thiểu (`min_gap_minutes`) và thời gian chờ tối thiểu trước khi đăng (`min_lead_minutes`).
- `limits`: Giới hạn số bài mỗi lần chạy (`max_posts_per_run`) và số lần cuộn trang (`max_scroll_steps`).
- `exclude_keywords`: Danh sách từ khóa cấm reup cần loại trừ.
- `image_processing`: Thông số xử lý ảnh (`crop_scale`, `flip_horizontal`).

## Các lệnh CLI (`fb_workflow.py`)

Chạy trợ giúp tổng quát:

```bash
python .agents/skills/fb-group-to-page/scripts/fb_workflow.py --help
```

Các lệnh con chính:

- `next-slots`: Tính các khung giờ lên lịch tiếp theo hợp lệ.
- `parse-reactions`: Quy đổi chuỗi lượt cảm xúc Facebook (ví dụ `1,2K`, `6,6 nghìn`, `Bạn và 204 người khác`) sang số nguyên.
- `check-post`: Kiểm tra bài viết đã tồn tại trong `data/history.json` hay chưa.
- `select-candidates`: Lọc trùng/từ khóa cấm và chọn bài theo đúng 3 bậc ưu tiên cảm xúc.
- `prepare`: Kiểm tra điều kiện, làm sạch caption, gắn nguồn, xử lý ảnh (`crop_scale` + `flip_horizontal`) và tạo gói nháp (`meta.json`, `caption.txt`, `images/`).
- `reprocess-draft`: Xử lý lại bộ ảnh trong `images/` từ `raw_images/` cho bài nháp có sẵn.
- `stage-uploads`: Sao chép ảnh đã xử lý vào thư mục upload của Browser Subagent.
- `mark`: Ghi nhận trạng thái bài viết (`scheduled`, `skipped`, `failed`) vào `data/history.json`.
- `update-names`: Cập nhật tên hiển thị Group hoặc Fanpage trong `config/sources.json`.

## Lưu ý an toàn & vận hành

- Mặc định chỉ thao tác ở chế độ **Lên lịch (Schedule)** trên Meta Business Suite, không tự ý bấm Đăng ngay.
- Nếu trình duyệt yêu cầu đăng nhập, 2FA, checkpoint hoặc CAPTCHA, phải dừng lại để người dùng xử lý thủ công trực tiếp trên trình duyệt.
- Thư mục `data/drafts/` (chứa ảnh tải về và gói nháp cục bộ) được loại trừ qua `.gitignore` để giữ repository nhẹ và sạch; chỉ `data/history.json` được lưu để đồng bộ trạng thái chống đăng trùng.
