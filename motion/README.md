# motion: video 9:16 cho sản phẩm

Nhập nội dung sản phẩm, xuất MP4 1080×1920 dài 14,8 giây cho TikTok, Reels và Shorts. Chiếc túi 3D tự bung thành từng lớp, giới thiệu ba chi tiết rồi ráp lại.

Thư mục này độc lập với `frontend/` và `backend/`. Hai phần đó không import gì từ đây, nên deploy Vercel không bị ảnh hưởng.

## Chạy

Cần Node ≥ 22.19 và FFmpeg.

```bash
cd motion
npm ci
npm run preview   # xem và chỉnh trong trình duyệt
npm run check     # kiểm tra lỗi, độ tương phản, vùng an toàn TikTok, thời gian đọc chữ
npm run render    # xuất renders/<số>-<tên>.mp4, mỗi dòng trong products.json một video
```

HyperFrames mặc định gửi thống kê sử dụng. Tắt bằng `npx hyperframes telemetry disable`.

## Đổi nội dung

Sửa `products.json`. Thêm một phần tử vào mảng là thêm một video.

| Trường | Ý nghĩa |
| --- | --- |
| `hook` | Câu mở đầu, có mặt từ khung hình đầu tiên |
| `f1_*`, `f2_*`, `f3_*` | Tiêu đề và mô tả cho nắp, ngăn trước, lót trong |
| `name`, `price`, `cta` | Màn kết. `price` để trống thì không hiện |
| `leather` | Mã màu da |

Mô tả nên tối đa 5 từ, vì mỗi chi tiết chỉ hiện khoảng 1,7 giây.

## Đổi mô hình

`assets/bag.glb` là **túi mẫu dựng bằng code, không phải sản phẩm Leonardo**. Để quảng cáo sản phẩm thật, thay bằng file 3D của sản phẩm đó, xuất GLB với:

- bảy object tên `back`, `gusset`, `lining`, `front`, `pocket`, `flap`, `handle`;
- vật liệu tên `leather`, `edge`, `thread`, `brass`, `lining`. Vật liệu tên khác giữ nguyên như trong file;
- tỉ lệ 1 đơn vị = 10 cm, mặt trước hướng +Z, đáy túi ở y = 0. Túi khác cỡ nhiều so với 32 × 24 × 9,5 cm thì chỉnh lại `cam` và `gap` trong `scene.js`.

Dựng lại túi mẫu (Python 3.13, Blender chạy ngầm qua gói `bpy`, tải khoảng 1 GB):

```bash
python3.13 -m venv model/.venv && model/.venv/bin/pip install bpy==5.3.1
model/.venv/bin/python -I model/build_bag.py assets
```

## Cấu trúc

- `index.html`: chữ, nền, âm thanh và mốc thời gian (HyperFrames + GSAP)
- `scene.js`: ánh sáng, camera, bung và ráp lớp (Three.js). Đổi mốc thời gian thì sửa cả hai file
- `model/build_bag.py`: dựng túi mẫu

Giấy phép: phông Be Vietnam Pro (OFL, `assets/fonts/OFL.txt`), hiệu ứng âm thanh Pixabay (`assets/sfx/CREDITS.md`).
