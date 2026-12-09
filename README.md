# AI E-LEARNING PRO

Phần mềm Windows phân tích PowerPoint, ghi **Title vào Slide Properties của iSpring Suite**, tạo **Speaker Notes** và đồng bộ **Audio/Video vào Narration của iSpring**.

Trạng thái: **Giai đoạn 5**, gồm khung ứng dụng, quản lý dự án, đọc PowerPoint và dữ liệu iSpring. Chưa có thao tác ghi.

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

## Khóa API AI (từ Giai đoạn 6)

Không ghi khóa API vào mã hay cấu hình. Đặt biến môi trường người dùng `ANTHROPIC_API_KEY` trên máy. Ứng dụng chỉ gửi **văn bản slide** ra API khi bạn bật tùy chọn trong Cài đặt.
