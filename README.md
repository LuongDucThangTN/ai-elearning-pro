# AI E-LEARNING PRO

Phần mềm Windows phân tích PowerPoint, ghi **Title vào Slide Properties của iSpring Suite**, tạo **Speaker Notes** và đồng bộ **Audio/Video vào Narration của iSpring**.

Trạng thái: **Giai đoạn 6**: AI đề xuất Title, bảng duyệt, ghi Title vào Slide Properties iSpring (có sao lưu và kiểm chứng).

- Báo cáo khảo sát và kết quả xác minh: [docs/01-bao-cao-khao-sat.md](docs/01-bao-cao-khao-sat.md)
- Kiến trúc: [docs/04-kien-truc.md](docs/04-kien-truc.md)
- Script thử nghiệm ghi Title/Narration (Giai đoạn 2–3, đã xác minh với iSpring Suite 11.25): [scripts/ispring_write_poc.py](scripts/ispring_write_poc.py)

## Cài đặt (Windows, Python 3.12)

```bat
cd /d E:\
git clone https://github.com/LuongDucThangTN/ai-elearning-pro.git AI_ELEARNING_PRO_V2
cd AI_ELEARNING_PRO_V2
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -e .[dev]
```

## Chạy

```bat
.venv\Scripts\activate
python -m ai_elearning_pro
```

Dự án được lưu ở `Documents\AI_ELEARNING_PRO_Projects\<tên>\`. File PowerPoint gốc **không bao giờ bị sửa**: ứng dụng làm việc trên bản sao trong `work\`. Bản sao này đi kèm thư mục dự án iSpring cùng tên.

## Kiểm thử

```bat
python -m pytest -q
rem kiểm thử với file iSpring thật (chỉ đọc):
set AIEP_SAMPLE_PPTX=J:\...\1. LESSON-1-THE-ENVIRONMENT - AUTO_TEST.pptx
python -m pytest -q tests\integration
```

## Cấu trúc

```
src/ai_elearning_pro/
  core/       mô hình dữ liệu, trạng thái
  infra/      cấu hình, logging, SQLite, backup, nhận diện môi trường
  readers/    đọc PPTX, dữ liệu iSpring (tag + thư mục dự án), ảnh xem trước (PowerPoint COM)
  services/   quản lý dự án
  ui/         giao diện PySide6
  analyzers/ matching/ writers/ verify/ reports/   (các giai đoạn sau)
```

## AI miễn phí trên máy (mặc định)

Ứng dụng **không dùng dịch vụ trả phí**. AI đặt Title chạy trên máy qua **LM Studio**:

1. Mở LM Studio, tải và nạp (Load) một mô hình hướng dẫn (instruct) hỗ trợ tiếng Việt, ví dụ Qwen2.5 7B Instruct (Q4) cho GPU 6 GB.
2. Vào tab **Developer** → **Start Server** (cổng 1234).
3. Trong ứng dụng: **Tạo Title iSpring** → **AI đề xuất Title**.

Không có LM Studio thì chọn "Gợi ý cơ bản (không dùng AI)". Tùy chọn API Claude trả phí (`pip install -e .[cloud]`) bị tắt mặc định và không hiện trên giao diện.
