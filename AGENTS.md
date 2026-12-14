# Quy tắc làm việc trong Workspace Facebook (`e:\FB`)

## 1. Mục tiêu dự án
Thu thập các bài viết dạng ảnh đạt tiêu chí từ Facebook Group (`https://www.facebook.com/groups/3628283893983270`) và lên lịch đăng lên Fanpage đích (`https://www.facebook.com/profile.php?id=61597297824260`) thông qua **Meta Business Suite**.

---

## 2. Tiêu chuẩn chọn bài (Filtering Rules)
- **Định dạng hợp lệ:** Chỉ lấy **bài ảnh** (ảnh đơn hoặc album nhiều ảnh).
  - Nếu bài gốc là **album nhiều ảnh**, bắt buộc tải **đủ toàn bộ ảnh trong album theo đúng thứ tự** và đăng gộp thành **một bài viết duy nhất** trên Fanpage (không tách thành nhiều bài lẻ).
- **Ngưỡng tương tác & Thứ tự ưu tiên:** Chỉ lấy bài có tổng cảm xúc **>= 200** (parse đúng mọi định dạng Facebook như `200`, `1,2K`, `5,4K`, `1,2 nghìn`, `3.450`, `Bạn và 204 người khác`), nhưng **bắt buộc chọn theo thứ tự ưu tiên từ cao xuống thấp**:
  1. **Ưu tiên 1:** Bài đạt từ **5.000 cảm xúc trở lên** (`>= 5.000`).
  2. **Ưu tiên 2:** Nếu đã hết bài `>= 5.000`, mới lấy bài từ **1.000 đến dưới 5.000 cảm xúc** (`1.000 – 4.999`).
  3. **Ưu tiên 3:** Nếu không còn bài từ `1.000` trở lên, mới lấy bài từ **200 đến dưới 1.000 cảm xúc** (`200 – 999`).
  - Trong cùng một bậc ưu tiên, sắp xếp giảm dần theo số lượt cảm xúc (bài nhiều cảm xúc hơn lấy trước).
- **Loại trừ bắt buộc:**
  - Bài video, Reels, GIF động dạng video, livestream.
  - Bài chỉ có chữ (text-only), bài chia sẻ link, thăm dò ý kiến (poll) không có ảnh gốc.
  - Bài ghim hoặc thông báo từ quản trị viên Group.
  - Bài bán hàng, quảng cáo, tiếp thị liên kết (affiliate), kêu gọi inbox mua hàng.
  - Bài có nội dung hoặc bình luận của tác giả ghi rõ không cho phép đăng lại (`cấm reup`, `không reup`, `ko reup`, `không mang đi`, `do not repost`, `no repost`).
  - Bài có nội dung nhạy cảm, vi phạm tiêu chuẩn cộng đồng hoặc chứa yếu tố gây tranh cãi tiêu cực.
  - Bài đã tồn tại trong `data/history.json`.

---

## 3. Quy chuẩn Caption & Ghi nguồn (Bắt buộc)
- **Lấy trọn nội dung gốc:** Trước khi sao chép caption, luôn bấm nút **"Xem thêm" / "See more"** nếu bài bị rút gọn để tránh mất chữ. Tuyệt đối không tự ý bịa thêm thông tin ngoài nội dung gốc.
- **Làm sạch chữ rác & xóa hashtag:** Xóa bỏ các nhãn giao diện bị dính vào cuối/trong đoạn văn (`Xem thêm`, `Thu gọn`, `See more`, `See less`) và xóa toàn bộ hashtag (`#...`) khỏi caption, chỉ giữ nguyên nội dung chữ gốc.
- **Định dạng dòng ghi nguồn:** Cuối mỗi caption bắt buộc gắn dòng nguồn (cách caption gốc đúng 1 dòng trống) theo cấu trúc chuẩn (chỉ để tên chủ post, không kèm tên Group):
  `Nguồn: <Tên tác giả>`
- **Bài đăng ẩn danh:** Nếu bài viết trong Group đăng ở chế độ ẩn danh, đặt `<Tên tác giả>` là `Thành viên ẩn danh`.
- **Bài ảnh không có caption:** Nếu bài gốc chỉ có ảnh và không có chữ caption (hoặc chỉ có hashtag sau khi lọc), nội dung bài đăng trên Fanpage chỉ gồm đúng dòng ghi nguồn.

- **Quy chuẩn xử lý ảnh (Bắt buộc):** Khi đóng gói bài nháp trước khi lên lịch (`fb_workflow.py prepare`), mọi ảnh lấy từ Group phải giữ bản gốc trong `raw_images/` và tự động xử lý bản đăng tại `images/` theo cấu hình `image_processing` trong `config/sources.json`:
  1. **Cắt ảnh còn ~90% (`crop_scale: 0.9`):** Cắt đều từ tâm (center-crop) giữ 90% kích thước gốc.
  2. **Lật ngang trái ↔ phải (`flip_horizontal: true`):** Lật gương từ trái sang phải / phải sang trái, tuyệt đối không lật ngược trên-dưới.

---

## 4. Quy tắc Lên lịch & An toàn tài khoản
- **Chế độ đăng:** Chỉ thực hiện qua **Meta Business Suite** ở chế độ **Lên lịch (Schedule)**. Không tự ý bấm **Đăng ngay (Publish now)** trừ khi người dùng yêu cầu trực tiếp.
- **Xác minh Fanpage đích:** Trước khi soạn thảo hoặc lên lịch, luôn kiểm tra đúng Fanpage đang chọn có `asset_id=61597297824260`.
- **Giới hạn tần suất:** Tuân thủ các giới hạn trong `config/sources.json` (mặc định tối đa `5` bài mỗi lần chạy), cuộn trang và thao tác tự nhiên, từ tốn như người dùng thật để tránh checkpoint.
- **Không vượt CAPTCHA / xác minh bảo mật:** Nếu trình duyệt yêu cầu đăng nhập, xác thực 2 yếu tố (2FA), kiểm tra bảo mật (checkpoint) hoặc CAPTCHA, phải **dừng lại ngay** và thông báo để người dùng tự xử lý trực tiếp trên trình duyệt.
- **Ghi nhận lịch sử:** Mọi bài đã xử lý với bất kỳ trạng thái nào (`scheduled`, `skipped`, `failed`) đều phải được ghi vào `data/history.json` để tránh quét hoặc đăng trùng lặp.

---

## 5. Quy trình thực thi (Skill Reference)
Khi người dùng yêu cầu quét Group Facebook, lấy bài về Fanpage, hoặc lên lịch bài ảnh từ Group, phải kích hoạt và tuân thủ đầy đủ quy trình từng bước trong:
- `.agents/skills/fb-group-to-page/SKILL.md`
