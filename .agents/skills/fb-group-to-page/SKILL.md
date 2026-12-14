---
name: fb-group-to-page
description: >-
  Lấy bài ảnh (đơn hoặc trọn bộ album nhiều ảnh) từ Facebook Group theo thứ tự
  ưu tiên cảm xúc (>= 5.000 -> 1.000-4.999 -> 200-999), cắt ảnh còn 90%
  (center-crop) và lật ngang trái-phải (không lật ngược), giữ caption gốc (xóa
  hashtag) và dòng ghi nguồn chỉ tên chủ post (Nguồn: <Tên tác giả>), rồi tự
  động lên lịch đăng lên Fanpage qua Meta Business Suite. Kích hoạt khi người
  dùng yêu cầu quét group Facebook, lấy bài về Fanpage, hoặc lên lịch bài ảnh
  từ group.
---

# Quy trình Lấy bài ảnh từ Facebook Group & Lên lịch Fanpage

## Tệp cấu hình & công cụ hỗ trợ

* Cấu hình nguồn, ngưỡng cảm xúc và khung giờ: [sources.json](../../../config/sources.json)
* Lịch sử bài đã xử lý (chống đăng trùng): [history.json](../../../data/history.json)
* Mẫu caption, ghi nguồn và quy đổi cảm xúc: [caption-templates.md](./references/caption-templates.md)
* Script chuẩn hóa dữ liệu & lịch đăng: [fb_workflow.py](./scripts/fb_workflow.py)

---

## Bước 1 — Đọc cấu hình & tính khung giờ lên lịch

1. Đọc `config/sources.json` và `data/history.json`.
2. Tính trước các khung giờ lên lịch tiếp theo (`Asia/Ho_Chi_Minh`) dựa trên `max_posts_per_run` (mặc định `5`):
   ```bash
   python .agents/skills/fb-group-to-page/scripts/fb_workflow.py next-slots --count 5
   ```

---

## Bước 2 — Thu thập bài ảnh đạt tiêu chí từ Group (`browser` subagent)

Giao nhiệm vụ cho `browser` subagent mở URL Group đang bật trong `config/sources.json` (mặc định `https://www.facebook.com/groups/3628283893983270`):

1. **Kiểm tra phiên đăng nhập:** Nếu Facebook yêu cầu đăng nhập, 2FA, checkpoint hoặc CAPTCHA, dừng ngay và nhờ người dùng tự thao tác trong cửa sổ trình duyệt, sau đó dùng `send_message` để tiếp tục trên đúng tab đó.
2. **Lưu tên Group:** Lấy chính xác tên hiển thị của Group; nếu `name` trong `config/sources.json` đang trống, cập nhật ngay bằng:
   ```bash
   python .agents/skills/fb-group-to-page/scripts/fb_workflow.py update-names --group-id 3628283893983270 --group-name "<Tên group>"
   ```
3. **Cuộn và gom danh sách ứng viên (trong phạm vi `max_scroll_steps` lần cuộn):**
   * **Bỏ qua ngay:** bài ghim/thông báo admin, video/Reels, bài chỉ có chữ/link/poll, bài bán hàng/livestream, bài có từ khóa cấm reup, và bài đã tồn tại trong `data/history.json` (kiểm tra bằng `fb_workflow.py check-post --post-id <id> --post-url <url>`).
   * **Kiểm tra cảm xúc:** Phải đạt `>= 200` (kiểm tra bằng `fb_workflow.py parse-reactions "<chuỗi>"` nếu là dạng rút gọn như `1,2K`, `6,6K`, `Bạn và ... người khác`). Có thể dừng cuộn sớm nếu đã gom đủ số lượng bài cần lấy ở **Ưu tiên 1 (`>= 5.000` cảm xúc)**.
   * **Lấy trọn caption:** Bấm **"Xem thêm" / "See more"** trước khi trích xuất chữ.
   * **Lấy tên tác giả & permalink:** Nếu là bài ẩn danh thì dùng `Thành viên ẩn danh`.
   * **Trích xuất trọn bộ album ảnh:**
     * Bài 1 ảnh: mở trình xem ảnh để lấy URL `scontent` độ phân giải cao nhất.
     * Bài nhiều ảnh (đặc biệt khi lưới ảnh có dấu `+N`): mở thẳng trình xem ảnh/permalink của bài, duyệt lần lượt **từng ảnh một từ đầu đến cuối album** và lấy đủ toàn bộ URL `scontent` theo đúng thứ tự (`01`, `02`, `03`, ...).
4. **Chọn bài theo thứ tự ưu tiên 3 bậc (`select-candidates`):**
   * Ghi danh sách bài ứng viên ra file JSON tạm (mỗi bài gồm `post_id`, `post_url`, `author`, `reactions_raw`, `caption`, `image_urls`) và chạy:
     ```bash
     python .agents/skills/fb-group-to-page/scripts/fb_workflow.py select-candidates --candidates-file "<path/to/candidates.json>" --count <N>
     ```
   * Script tự động lọc trùng/từ khóa cấm và chọn đúng theo thứ tự: **Ưu tiên 1 (`>= 5.000`) → Ưu tiên 2 (`1.000 – 4.999`) → Ưu tiên 3 (`200 – 999`)** (trong từng bậc sắp xếp giảm dần theo cảm xúc).
5. **Tải trọn bộ ảnh của các bài đã chọn:**
   * Tải toàn bộ `image_urls` về `data/drafts/<YYYY-MM-DD>/<post_id>/raw_images/` theo đúng thứ tự bằng `curl.exe -4` (ép IPv4). Nếu một edge `scontent.fhan*.fna.fbcdn.net` bị timeout kết nối, giữ nguyên path và query nhưng đổi host sang `scontent.xx.fbcdn.net` rồi tải lại.

---

## Bước 3 — Chuẩn hóa & đóng gói bài nháp

Với mỗi bài đã thu thập ở Bước 2, chạy lệnh đóng gói (ghi caption gốc ra file tạm rồi truyền `--caption-file` để tránh lỗi ký tự xuống dòng trên shell):

```bash
python .agents/skills/fb-group-to-page/scripts/fb_workflow.py prepare \
  --post-id "<post_id>" \
  --post-url "<post_url>" \
  --author "<author>" \
  --group-id "3628283893983270" \
  --group-name "<Tên group>" \
  --reactions "<raw_reactions>" \
  --images-dir "data/drafts/<YYYY-MM-DD>/<post_id>/raw_images" \
  --caption-file "data/drafts/<YYYY-MM-DD>/<post_id>/raw_caption.txt"
```

* Lệnh `prepare` sẽ tự kiểm tra trùng lặp, ngưỡng `>= 200`, từ khóa cấm reup, xóa chữ rác giao diện (`Xem thêm`, `See more`) và toàn bộ hashtag (`#...`), tự động xử lý từng ảnh theo cấu hình `image_processing` trong `config/sources.json` (**cắt center-crop còn 90% so với ảnh gốc và lật ngang trái ↔ phải, tuyệt đối không lật ngược trên-dưới**), xuất vào `images/` (`01`, `02`, ...), gắn dòng `Nguồn: <Tên tác giả>` vào `caption.txt` và sinh `meta.json`.
* Nếu cần xử lý lại ảnh cho một bài nháp đã có từ `raw_images/`, chạy:
  ```bash
  python .agents/skills/fb-group-to-page/scripts/fb_workflow.py reprocess-draft --draft-dir "data/drafts/<YYYY-MM-DD>/<post_id>"
  ```
* Nếu bài bị từ chối (exit code `2` do dưới 200 cảm xúc hoặc dính `exclude_keywords`), ghi nhận ngay vào lịch sử để không quét lại:
  ```bash
  python .agents/skills/fb-group-to-page/scripts/fb_workflow.py mark --post-id "<post_id>" --status skipped --post-url "<post_url>" --reason "<reason>"
  ```

---

## Bước 4 — Lên lịch đăng từng bài album trên Meta Business Suite (`browser` subagent)

1. Mở trình soạn thảo của đúng Fanpage đích theo `business_suite_composer_url` trong `config/sources.json`:
   `https://business.facebook.com/latest/composer?asset_id=1464207563449635`
   (Nếu cần đăng nhập/2FA, tạm dừng nhờ người dùng xử lý rồi tiếp tục). Luôn xác minh đúng Fanpage `Hội Chó Xấu Việt Nam` (Page ID `61597297824260`) và chỉ thao tác trong origin `https://business.facebook.com` để không làm mất tệp trong `browser_sandbox/uploads/`.
2. **Xử lý lần lượt từng bài một** (mỗi bài trên Group tương ứng **một bài đăng duy nhất** trên Fanpage chứa trọn bộ album ảnh của bài đó):
   * **Đưa ảnh vào vùng upload của Browser Subagent:** Chạy `stage-uploads` ngay trước khi tải ảnh lên cho bài hiện tại (vì `browser_sandbox/uploads/` tự xóa khi subagent kết thúc lượt hoặc đổi domain):
     ```bash
     python .agents/skills/fb-group-to-page/scripts/fb_workflow.py stage-uploads \
       --draft-dir "data/drafts/<YYYY-MM-DD>/<post_id>" \
       --uploads-dir "<Artifact Directory Path>/browser_sandbox/uploads"
     ```
   * Giao cho `browser` subagent (nên dùng một phiên subagent mới mỗi khi vừa stage ảnh nếu phiên cũ từng rẽ sang domain khác) tải toàn bộ `filenames` vào cùng một bài; với bài album nhiều ảnh, gọi `fileChooser.setFiles('<filename>')` **lần lượt từng ảnh một** theo đúng thứ tự `01`, `02`, `03`, ... để tránh lỗi mảng tệp.
   * Dán nguyên văn nội dung trong `caption.txt` vào khung văn bản bài viết.
   * **Kiểm tra trước khi bấm Lên lịch:** Xác nhận khung xem trước hiển thị đủ số lượng ảnh của album (`image_count`) và giữ nguyên dòng `Nguồn: ...` ở cuối.
   * Bật **Lên lịch (Schedule)**, nhập đúng ngày & giờ theo kết quả `next-slots` (múi giờ `Asia/Ho_Chi_Minh`), bấm **Lên lịch (Schedule)** và chờ thông báo xác nhận lên lịch thành công.

---

## Bước 5 — Ghi lịch sử & báo cáo kết quả

1. Sau khi mỗi bài được lên lịch thành công trên Meta Business Suite, ghi lại vào `data/history.json`:
   ```bash
   python .agents/skills/fb-group-to-page/scripts/fb_workflow.py mark \
     --post-id "<post_id>" \
     --status scheduled \
     --post-url "<post_url>" \
     --author "<author>" \
     --group-name "<Tên group>" \
     --reactions <count> \
     --reaction-tier "<tier_name>" \
     --image-count <image_count> \
     --scheduled-at "<slot_iso>" \
     --draft-dir "data/drafts/<YYYY-MM-DD>/<post_id>"
   ```
   *(Nếu lỗi khi lên lịch, ghi `--status failed --reason "<chi tiết lỗi>"` để kiểm tra lại).*
2. Trả về bảng tổng kết ngắn gọn cho người dùng gồm: **STT | Tác giả | Cảm xúc | Số ảnh | Thời gian lên lịch | Link bài gốc**.
