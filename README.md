# TFT Mùa 19 • Perfect Synergies (0 Dư)

Công cụ tìm đội hình **100% Tròn Hệ (0 dư tộc/hệ)** cho **Đấu Trường Chân Lý Mùa 19 — Nhạc Hội Muôn Màu**, tích hợp:
- **🔥 Bài Meta (Core → Xoay Tròn Hệ 0 Dư):** giữ 2–4 tướng Core theo meta, các slot còn lại tự động xoay đủ Tank/Dmg và 0 dư hệ.
- **🔓 Quy tắc mở khóa 32 tướng đặc thù:** Smeech (Lv9 + ≥9 tộc/hệ thường), Sona (Lv10 + Collab 3+), Baron Nashor (Malzahar), Ngộ Không/Janna/Lee Sin (Xayah), Akali K/DA (12★), Pyke/Rakan/Seraphine... không tự dính vào đội hình trừ khi bài tự mở khóa được hoặc bạn tự ghim bắt buộc.
- **⬡ Bàn Cờ 4×7 TFT:** kéo thả, tự xếp tiền/hậu tuyến, cảnh báo Amumu (Emo), kiểm tra điều kiện mở khóa trực tiếp.
- **⚙️ Tự động cập nhật Meta 24/7 miễn phí** qua GitHub Actions + Riot Games TFT API.

## Cấu hình tự động cập nhật Meta trên GitHub (Miễn phí 100%)

1. **Bật GitHub Pages** để mở web trên cả máy tính và điện thoại:
   - Vào `Settings → Pages`
   - Ở mục **Build and deployment**, chọn `Deploy from a branch` → Branch `main` / `/ (root)` → bấm **Save**.
   - Sau 1–2 phút web sẽ chạy tại `https://<ten-github>.github.io/<ten-repo>/`.

2. **Thêm `RIOT_API_KEY` để GitHub Actions tự kéo Meta mỗi 12 giờ:**
   - Truy cập [developer.riotgames.com](https://developer.riotgames.com/) → đăng nhập tài khoản Riot.
   - *(Lưu ý quan trọng)*: **Development API Key** mặc định sẽ hết hạn sau **24 giờ**. Để chạy tự động lâu dài, bấm **Register Product → Personal Product** (miễn phí, chọn ứng dụng cá nhân) để lấy **Personal API Key** không hết hạn mỗi ngày.
   - Vào repo GitHub: `Settings → Secrets and variables → Actions → New repository secret`
     - Name: `RIOT_API_KEY`
     - Secret: dán key `RGAPI-...` của bạn.
   - *(Tùy chọn)* Thêm biến `RIOT_PLATFORM` (`vn2` hoặc `kr`) và `RIOT_REGION` (`sea` cho `vn2`, `asia` cho `kr`) ở tab **Variables** (mặc định là `kr` / `asia`).

3. **Chạy thử ngay lần đầu:**
   - Vào tab **Actions** → chọn **Auto Update TFT Set 19 Meta** → bấm **Run workflow**.
   - Workflow sẽ tự cập nhật `meta.json` và `meta-data.js`, trang GitHub Pages tự động nhận Meta mới nhất mỗi khi bạn mở web!
