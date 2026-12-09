# AI E-LEARNING PRO: Thiết kế kiến trúc (Giai đoạn 4)

Phiên bản 0.1, ngày 09/12/2026. Trạng thái: **chờ phê duyệt**. Chưa lập trình.

Căn cứ: báo cáo Giai đoạn 1–3 (`giai-doan-1/bao-cao-khao-sat-giai-doan-1.md`). Môi trường đích: Windows 11 64-bit, PowerPoint Microsoft 365 64-bit, iSpring Suite 11.25, Python 3.12.

---

## 1. Nguyên tắc thiết kế

1. **Không bao giờ sửa file gốc.** Mọi thao tác ghi đều làm trên một *bản làm việc* (copy PPTX + thư mục dự án iSpring) trong thư mục dự án của app. Có backup trước mỗi lần ghi.
2. **Phân tích ≠ Ghi.** AI chỉ tạo *đề xuất*. Chỉ khi người dùng xác nhận trong Bảng duyệt thì Writer mới được ghi.
3. **Ghi qua định dạng file, không qua giao diện.** Đã xác minh: Title = tag `GENSWF_SLIDE_TITLE`; Narration = `ISPRING_PRESENTATION_INFO_2` + `audio2/video2` + `presentations2.xml`. UI Automation chỉ là phương án dự phòng (không làm ở v1).
4. **Mọi bước ghi đều phải kiểm chứng lại** bằng cách đọc lại file sau khi ghi (Verifier), không tin vào việc "đã chạy xong".
5. **Mặc định chạy cục bộ (offline).** Chỉ gửi dữ liệu ra dịch vụ ngoài (LLM API) khi người dùng bật và đồng ý trong Cài đặt.
6. **Mô-đun độc lập**, giao tiếp qua các model dữ liệu chung; mỗi mô-đun kiểm thử riêng được.

---

## 2. Sơ đồ tổng thể

```
┌──────────────────────────── UI (PySide6) ────────────────────────────┐
│ Trang chủ │ Dự án │ PowerPoint │ Title │ Notes │ Audio │ Video │      │
│ Ghép media │ Narration │ Kiểm tra │ Báo cáo │ Cài đặt                 │
└───────────────┬──────────────────────────────────────────────────────┘
                │ gọi qua Service layer (chạy nền bằng QThreadPool/Job queue)
┌───────────────▼──────────────────────────────────────────────────────┐
│ app/services:  ProjectService · AnalysisService · ReviewService ·     │
│                WriteService · VerifyService · ReportService           │
└──┬──────────────┬──────────────┬───────────────┬───────────────┬─────┘
   │              │              │               │               │
┌──▼───────┐ ┌────▼──────┐ ┌─────▼──────┐ ┌──────▼──────┐ ┌──────▼─────┐
│ readers  │ │ analyzers │ │ matching   │ │ writers     │ │ verify     │
│ pptx     │ │ slide/AI  │ │ notes      │ │ notes(pptx) │ │ reopen &   │
│ docs     │ │ title     │ │ audio      │ │ ispring     │ │ compare    │
│ media    │ │ asr/ocr   │ │ video      │ │  title/narr │ │            │
└──────────┘ └───────────┘ └────────────┘ └─────────────┘ └────────────┘
   │                 │                                │
┌──▼─────────────────▼────────────────────────────────▼────────────────┐
│ infra: SQLite (project DB) · config · logging · backup · ffmpeg ·     │
│        model registry (Whisper, embedding, OCR, LLM)                  │
└───────────────────────────────────────────────────────────────────────┘
```

---

## 3. Cấu trúc mã nguồn

```
ai_elearning_pro/
  app/
    main.py                 # khởi động, DI container
    ui/                     # PySide6: windows, pages, widgets, models (QAbstractTableModel)
      pages/  home.py project.py pptx.py title.py notes.py audio.py video.py
              matching.py narration.py verify.py report.py settings.py
      widgets/ slide_preview.py media_player.py review_table.py log_panel.py
    services/               # điều phối, không chứa logic phân tích
  core/
    models.py               # dataclass/pydantic: Slide, NarrationSegment, MediaAsset, Proposal, ...
    status.py               # enum trạng thái
  readers/
    pptx_reader.py          # python-pptx + lxml: text, bảng, chart, SmartArt, notes, tags iSpring
    slide_renderer.py       # PowerPoint COM → PNG từng slide (preview + OCR/vision)
    doc_reader.py           # TXT/DOCX/PDF → đoạn văn có chỉ số vị trí
    media_probe.py          # ffprobe: metadata, thời lượng, track
    ispring_reader.py       # đọc tag ISPRING_*, INFO_2, audio2/video2
  analyzers/
    slide_analyzer.py       # tổng hợp nội dung slide + ngữ cảnh trước/sau
    ocr.py                  # PaddleOCR/Tesseract (đã có trên máy) cho ảnh/hình
    title_generator.py      # LLM/luật → Title, khử trùng lặp, nhất quán
    asr.py                  # faster-whisper (tiếng Việt), VAD, phát hiện nhạc/không lời
    video_analyzer.py       # keyframe (ffmpeg scene detect), OCR khung hình, ASR âm thanh
    embeddings.py           # sentence-transformers đa ngữ / tiếng Việt
  matching/
    notes_aligner.py        # phân bổ lời thuyết minh → slide (giữ nguyên văn)
    media_matcher.py        # ghép audio/video ↔ slide, độ tin cậy
  writers/
    notes_writer.py         # ghi Speaker Notes vào bản PPTX mới
    ispring_title_writer.py # GENSWF_SLIDE_TITLE
    ispring_narration_writer.py  # INFO_2 + audio2/video2 + presentations2 + timing
    backup.py
  verify/
    verifier.py             # mở lại file, so sánh với kế hoạch ghi
  reports/
    excel_report.py  log_export.py
  infra/
    db.py  config.py  logging_setup.py  ffmpeg.py  paths.py
tests/
  unit/  integration/  fixtures/ (PPTX mẫu nhỏ + clip ngắn)
```

---

## 4. Mô hình dữ liệu (SQLite, mỗi dự án một file `project.db`)

| Bảng | Trường chính |
|---|---|
| `project` | id, tên, đường dẫn PPTX gốc, hash gốc, thư mục làm việc, phiên bản iSpring, tạo lúc |
| `slide` | idx, ppt_slide_id, ispring_slide_id (GUID), title_ppt, text, notes_hiện_có, ảnh_preview, tóm_tắt_AI |
| `source_doc` / `segment` | file, đoạn #, vị trí ký tự, nội dung nguyên văn (hash), trạng thái phân bổ |
| `media_asset` | path, loại (audio/video), hash, thời lượng, codec, có_lời_nói, transcript, keyframes |
| `proposal` | slide_idx, loại (title/notes/audio/video), giá trị, độ tin cậy, lý do, trạng thái |
| `write_op` | lần ghi, loại, đích, trước/sau (hash), kết quả, thời điểm |
| `log` | thời điểm, mức, mô-đun, thông điệp |

Trạng thái (`proposal.status`): `chua_phan_tich → dang_phan_tich → da_de_xuat → can_kiem_tra → da_xac_nhan → da_ghi → (loi | chua_ho_tro)`.

---

## 5. Luồng xử lý chính

1. **Tạo dự án**: chọn PPTX (+ thư mục iSpring nếu có), file thuyết minh, audio, video → app copy PPTX sang thư mục làm việc, tính hash, đọc phiên bản iSpring (registry + `ISPRING_PROJECT_VERSION`).
2. **Phân tích PowerPoint**: đọc cấu trúc (python-pptx), render slide (COM, chỉ đọc), OCR ảnh, đọc tag iSpring hiện có (Title/Narration cũ được đánh dấu để *không ghi đè*).
3. **Title**: LLM nhận nội dung slide + ngữ cảnh ± 2 slide + dàn ý toàn bài → đề xuất Title; hậu kiểm: độ dài, trùng lặp, không chứa thông tin ngoài slide (đối chiếu từ khoá).
4. **Notes**: tách tài liệu thành câu/đoạn có chỉ số → embedding → **căn chỉnh đơn điệu** (dynamic programming theo thứ tự bài giảng, như DTW) giữa chuỗi đoạn và chuỗi slide; cho phép cắt đoạn tại ranh giới câu. Văn bản ghi ra được ghép từ các chuỗi con nguyên văn; kiểm tra hash để bảo đảm không mất/không trùng chữ.
5. **Audio/Video**: ffprobe → ASR (faster-whisper, tiếng Việt) → transcript có timestamp → so khớp với Notes/slide bằng embedding + căn chỉnh thứ tự; video thêm keyframe OCR. Audio dài dùng cho nhiều slide → đề xuất điểm cắt theo timestamp (chỉ ghi `range startTime/duration`, không cắt file gốc).
6. **Bảng duyệt**: hiển thị đề xuất; độ tin cậy < ngưỡng (cấu hình, mặc định 0.75) → `can_kiem_tra`, **không cho ghi tự động**.
7. **Ghi**: backup → `notes_writer` → `ispring_title_writer` → `ispring_narration_writer` (copy media vào `audio2/files` dạng WAV qua FFmpeg, video giữ MP4/chuyển MP4 H.264 nếu cần; tạo `info.xml`; thêm track vào INFO_2; cập nhật `presentations2.xml`, `GENSWF_ADVANCE_TIME`, `advTm`). Không ghi đè track cũ nếu chưa được phép.
8. **Kiểm chứng**: mở lại PPTX bằng python-pptx + đọc lại tag/thư mục → so với `write_op`; tuỳ chọn mở bằng PowerPoint COM để chắc chắn file hợp lệ. Hướng dẫn người dùng mở trong iSpring để xác nhận lần cuối.
9. **Báo cáo**: Excel (openpyxl) gồm bảng phân bổ, tài nguyên chưa dùng, đoạn chưa phân bổ, lỗi, nhật ký.

---

## 6. Lớp ghi iSpring (thành phần cốt lõi)

- `IspringProject` (đọc/ghi): tìm thư mục dự án cạnh PPTX theo tên; nếu chưa có thì tạo cấu trúc chuẩn (`uuid`, `presentations*.xml`, `audio2`, `video2`, ...) và tag cấp bài như iSpring.
- Ghi ở **mức OOXML (zip + lxml)**, không phụ thuộc PowerPoint đang mở; kiểm tra file không bị khoá trước khi ghi.
- Hỗ trợ: nhiều clip một slide (`startTime` nối tiếp), audio + video cùng slide (cảnh báo phát chồng tiếng), `stepIndex` (mặc định 0).
- **Cổng phiên bản**: chỉ bật ghi khi phiên bản iSpring thuộc danh sách đã kiểm chứng (hiện: 11.25, project 9.3). Phiên bản khác → trạng thái `chua_ho_tro` + gợi ý chạy bài kiểm tra tương thích (tái hiện thí nghiệm Giai đoạn 2–3).
- Bộ kiểm thử dùng chính file mẫu do iSpring tạo (LESSON-1) làm "golden file".

---

## 7. AI và mô hình

| Việc | Mặc định (offline) | Tuỳ chọn (cần đồng ý) |
|---|---|---|
| Nhận dạng tiếng nói | faster-whisper `large-v3` / `medium` (GPU nếu có) | — |
| Embedding | `bkai-foundation-models/vietnamese-bi-encoder` hoặc `multilingual-e5` | — |
| OCR | PaddleOCR (vi) / Tesseract đã có | — |
| Đặt Title, hiểu ngữ cảnh | luật + tóm tắt từ khoá (chất lượng thấp hơn) | LLM API (Claude) qua khoá API của người dùng; chỉ gửi văn bản slide, không gửi file |
| Hiểu khung hình video | OCR + transcript | mô hình vision qua API |

Tên mô hình cụ thể sẽ được kiểm tra lại (phiên bản, giấy phép, tốc độ trên máy) ở Giai đoạn 6–8 trước khi chốt.

---

## 8. Công nghệ

Python 3.12 · PySide6 · python-pptx + lxml · pywin32 (COM, chỉ dùng để render/kiểm tra) · FFmpeg/ffprobe · faster-whisper · sentence-transformers · PaddleOCR/Tesseract · openpyxl · SQLite · pydantic · pytest · PyInstaller (đóng gói một thư mục; Nuitka cân nhắc sau).

---

## 9. An toàn, nhật ký, lỗi

- Backup tự động (`backups/<thời điểm>/`) trước mỗi lần ghi; nút "Khôi phục".
- Nhật ký có cấu trúc (JSON lines) + hiển thị trên UI; mọi thao tác ghi đều có bản ghi `write_op`.
- Phát hiện PowerPoint đang mở file đích / tiến trình POWERPNT treo → cảnh báo, không tự tắt.
- Không xoá media gốc, không ghi đè Narration có sẵn, không gửi dữ liệu ra ngoài khi chưa bật.

---

## 10. Kế hoạch các giai đoạn tiếp theo

| GĐ | Nội dung | Kết quả kiểm chứng |
|---|---|---|
| 5 | Khung app, quản lý dự án, DB, logging, backup, đọc PPTX + preview | Mở dự án, xem slide, test đơn vị |
| 6 | Slide Analyzer + Auto Title + **ghi Title iSpring** | Mở trong iSpring thấy Title |
| 7 | Smart Notes (căn chỉnh nguyên văn) + ghi Notes | Kiểm tra không mất/trùng chữ |
| 8 | Audio/Video Analyzer (ASR, keyframe, OCR) | Transcript + metadata đúng |
| 9 | Media Matching + Bảng duyệt | Độ tin cậy, chỉnh tay |
| 10 | **Narration Sync** (audio + video) | Mở trong iSpring phát đúng slide |
| 11 | Kiểm thử tổng thể, đóng gói PyInstaller | Bộ cài chạy trên máy sạch |

## 11. Câu hỏi cần người dùng quyết định

1. **Dùng LLM qua API** (ví dụ Claude) để đặt Title và phân bổ Notes chất lượng cao, hay chỉ chạy offline? (API có phí theo lượng dùng, cần khoá API.)
2. **Thư mục mã nguồn**: dùng `E:\AI_ELEARNING_PRO TNUE` (đang có mã cũ) hay tạo thư mục mới hoàn toàn, ví dụ `E:\AI_ELEARNING_PRO_V2`?
3. Có cần quản lý mã bằng GitHub (repo riêng tư) không?
