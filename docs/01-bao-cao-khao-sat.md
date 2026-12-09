# AI E-LEARNING PRO: Báo cáo khảo sát Giai đoạn 1

Ngày 09/12/2026. Máy A5, thư mục `E:\AI_ELEARNING_PRO TNUE`. Toàn bộ thao tác chỉ đọc: không cài đặt, không sửa registry, không sửa file gốc, không mở PowerPoint/iSpring bằng tự động hóa. Thư mục tạm `_survey_tmp` (chứa bản sao để giải nén) đã được xóa; `git status` không đổi.

Ký hiệu: **[XM]** = đã xác minh thực tế trên máy hoặc trong tài liệu chính thức. **[CXM]** = chưa xác minh. **[SL]** = suy luận, cần kiểm chứng.

## 1. Kết luận nhanh cho 2 câu hỏi ưu tiên

| Câu hỏi | Trả lời hiện tại | Mức chắc chắn |
|---|---|---|
| Ghi tự động Title trong Slide Properties của iSpring? | **Có khả năng cao là được, bằng cách ghi tag trong PPTX**, nhưng chưa có bằng chứng iSpring tự ghi Title vào tag nào. Không có API chính thức. | [CXM] |
| Đưa audio tự động vào Narration? | **Có khả năng cao là được**, qua cấu trúc `ISPRING_PRESENTATION_INFO_2` + thư mục `audio2`. Có dấu hiệu iSpring đã mở và giữ nguyên dự án do app ghi. | [SL] |
| Đưa video tự động vào Narration? | Narration Editor có hỗ trợ video (thủ công). Cấu trúc `<videoTracks/>` và thư mục `video2` tồn tại, nhưng **chưa có mẫu video thật** để biết định dạng. | [CXM] |

Không có API công khai nào của iSpring Suite để ghi Title hay Narration [XM]. Mọi phương án tự động hóa đều là (a) ghi trực tiếp định dạng lưu trữ nội bộ (không được iSpring cam kết, có thể đổi giữa các phiên bản) hoặc (b) điều khiển giao diện (UI Automation).

## 2. Môi trường máy tính [XM]

- **Windows**: Windows 11 Pro, build 10.0.26300.9974 (26H2), 64-bit.
- **PowerPoint**: Microsoft 365 Click-to-Run, **64-bit**, 16.0.20625.20174 (`C:\Program Files\Microsoft Office\root\Office16\POWERPNT.EXE`). Kênh cập nhật có vẻ là Current Channel [CXM].
- **Cảnh báo**: có 2 tiến trình `POWERPNT.EXE` chạy ẩn (PID 42824, 15764). Tài liệu cũ ghi rằng tiến trình treo làm `Presentations.Open` qua COM bị lỗi. Giai đoạn sau cần người dùng cho phép tắt chúng.
- **iSpring Suite 11**, bản **11.25.9002** (cài 02/12/2026) tại `C:\Program Files\iSpring\Suite 11\`. Không thấy dấu hiệu bản Suite AI/Max.
  - COM Add-in: `iSpringSuite11.Connect` (LoadBehavior=3).
  - TypeLib: iSpringSuite, iSpringSvr, iSpringMediaEditor. Không có .tlb/.chm/.h/Interop hay SDK soạn bài.
  - **Đã đọc toàn bộ typelib** (pythoncom.LoadTypeLib, không khởi tạo đối tượng) [XM]:
    - `ispring.dll` (Connect/ICallbackInterface): chỉ có callback nút ribbon (OnAudioNarration, OnVideoNarration, OnPresentationExplorer, OnPublishPresentation, OnInsertTextToSpeech…), mỗi hàm chỉ nhận đối tượng nút.
    - `iSpringSvr.exe`: IPresentationParser (ParsePresentation, GetNarrationInfo) và IMediaClipParser (ParseClip) chỉ để **đọc**.
    - `mediaeditor.exe` IEditor2: Launch(...) để **mở** Narration Editor, PresentationHasVideoNarration. Không có hàm import/ghi.
    - ⇒ **Không có API COM nào để ghi Title hay đưa audio/video vào Narration.**
  - "Player SDK" đi kèm chỉ là JS API cho bản đã publish, không dùng để soạn bài.
- **Python**: 3.10.11 và 3.12.8; `.venv` dự án (3.12.8) có pywin32, python-pptx 1.0.2, lxml, pydub, faster-whisper 1.2.1. **FFmpeg** có trong PATH (bản 2025-03-06).

## 3. Nơi iSpring lưu dữ liệu

### 3.1 Theo tài liệu chính thức [XM]
- Thư mục dự án nằm cạnh file PPTX, cùng tên. Audio narration ở `audio2\files` (WAV), video ở `video2\files`, kèm XML timing ([nguồn](https://ispringhelpdocs.com/ispring-suite/how-to-manage-your-ispring-project-files-128353002.html)).
- Title trong Slide Properties mặc định lấy từ tiêu đề slide PowerPoint, sửa bằng F2, có thể khác tiêu đề slide và giữ nguyên khi tiêu đề slide đổi ([nguồn](https://ispringhelpdocs.com/isuite9/managing-presentations/slide-properties/editing-slide-titles)).
- Nhập audio/video trong Narration Editor: chọn nhiều file, chế độ "Insert clips at the beginning of the slide" đặt mỗi file vào một slide liên tiếp, **theo thứ tự chữ cái tên file**; tùy chọn "Adjust slide duration" ([audio](https://ispringhelpdocs.com/isuite/narration-editor/managing-media-clips/importing-audio), [video](https://ispringhelpdocs.com/presenter/importing-video-2002124.html)). Tài liệu là bản cũ (Suite 8/Presenter); trang Suite 11 không mô tả chi tiết.
- iSpring SDK là sản phẩm riêng (mua theo báo giá), dùng để chuyển đổi PPT sang HTML5; tài liệu không cho thấy chức năng sửa Slide Properties hay Narration ([nguồn](https://www.ispringsolutions.com/ispring-sdk)).

### 3.2 Theo phân tích file thực tế trên máy [XM]
Không có customXml của iSpring. Mọi dữ liệu nằm trong `ppt/tags/tagN.xml`, gắn qua `<p:custDataLst>`:

**Cấp bài trình bày**: `ISPRING_UUID`, `ISPRING_RESOURCE_FOLDER`, `ISPRING_PRESENTATION_PATH`, `ISPRING_PROJECT_VERSION=9.3`, và `ISPRING_PRESENTATION_INFO_2` chứa XML:
```xml
<presentation2>
  <slides><slide id="{GUID}" pptId="1865"/> ...</slides>
  <narration>
    <audioTracks>
      <audioTrack duration="18373" name="Slide 01" resource="265a21c2" slideId="{GUID}"
                  startTime="0" stepIndex="0" volume="1" muted="false">
        <audio channels="1" format="s16" sampleRate="44100"/>
      </audioTrack>
    </audioTracks>
    <videoTracks/>
  </narration>
</presentation2>
```
**Cấp slide** (file do iSpring tự lưu): `ISPRING_SLIDE_ID_2`, `GENSWF_ADVANCE_TIME`, `ISPRING_CUSTOM_TIMING_USED`.

**Thư mục dự án**: `uuid`, `presentations2.xml` (danh sách resource), `audio2\<id>\info.xml` (mediaClip trỏ tới file WAV, thời lượng ms).

### 3.3 Về trường Title [CXM]
- Trong file do iSpring tự lưu (bài "PPT 01 - NNDTTS"), **không có giá trị Title nào ngoài tiêu đề placeholder của PowerPoint**. Lý do có thể là người dùng chưa từng sửa Title trong Slide Properties ở file này.
- Tag `GENSWF_SLIDE_TITLE` có xuất hiện, nhưng **chỉ trong file do app cũ ghi**, chưa thấy iSpring tự tạo. Vì vậy chưa thể khẳng định đây đúng là chỗ iSpring lưu Title.
- Một số file có tag cấp bài `ISPRING_PRESENTATION_COURSE_TITLE`, `ISPRING_PRESENTATION_TITLE` (tiêu đề khóa học, không phải tiêu đề slide).

## 4. Phương án kỹ thuật đề xuất (chờ duyệt)

1. **Ghi Title**: ghi tag cấp slide trong PPTX (bản sao), sau đó mở lại trong iSpring để kiểm tra Slide Properties. Nếu iSpring không nhận, dự phòng bằng UI Automation trên cửa sổ Slide Properties (pywinauto/UIA, ô Title sửa bằng F2).
2. **Audio Narration**: ghi `audio2` + `info.xml` + `presentations2.xml` + `audioTrack` trong INFO_2, rồi mở lại trong iSpring để xác nhận. Dự phòng: UI Automation với chức năng Import Audio, đặt từng file vào đúng slide (tránh giới hạn "theo thứ tự chữ cái").
3. **Video Narration**: cần một mẫu do iSpring tự tạo trước khi thiết kế.
4. **Phương án thay thế chính thức** (đã có sẵn trong iSpring): chuyển Speaker Notes thành giọng đọc bằng Text-to-Speech của iSpring. Không thay thế audio thật, chỉ nêu để người dùng biết.

## 5. Hai cách thử nghiệm (chờ người dùng chọn)

- **Cách 1**: người dùng tự thao tác trên bản sao (mô tả bên dưới), máy chỉ đọc để so sánh.
- **Cách 2**: Claude tự thao tác bằng điều khiển màn hình trên một bản sao, cần người dùng cho phép (a) tắt 2 tiến trình PowerPoint chạy ngầm và (b) điều khiển PowerPoint + iSpring. Cách này đồng thời đọc được cây UI Automation của Slide Properties và Narration Editor.

Nguồn bổ sung: [Editing Slide Titles (Suite 11)](https://ispringhelpdocs.com/ispring-suite/editing-slide-titles-59868876.html), [Managing Narrations](https://ispringhelpdocs.com/ispring-suite/managing-narrations-59867990.html).

## 6. Việc cần người dùng làm (Cách 1) để chốt câu hỏi 1–3

Thí nghiệm so sánh trước/sau (người dùng thao tác tay, máy chỉ đọc):
1. Sao chép một bài thật (ví dụ "PPT 01 - NNDTTS") sang thư mục thử.
2. Mở bản sao trong PowerPoint + iSpring Suite 11.
3. Trong **Slide Properties**: sửa Title của slide 2 và slide 3 thành chuỗi dễ nhận ra (ví dụ `TEST_TITLE_02`, `TEST_TITLE_03`).
4. Trong **Manage Narration**: nhập 1 file audio cho slide 2 và **1 file video** cho slide 3, rồi Save & Close.
5. Lưu PPTX, đóng PowerPoint, báo đường dẫn file.

Sau đó sẽ đọc và so sánh tag, thư mục `audio2`/`video2` trước và sau để xác định chính xác nơi lưu Title và cấu trúc video narration.

## 7. Kết quả thử nghiệm thực tế (09/12/2026) [XM]

Người dùng đã thao tác tay trong iSpring Suite 11 trên bản sao `1. LESSON-1-THE-ENVIRONMENT - Copy.pptx` (20 slide): sửa Title slide 2 và 3, nhập 1 audio vào slide 2, nhập 1 video vào slide 3, sau đó lưu. Claude giải nén một bản sao và chỉ đọc.

### 7.1 Title trong Slide Properties: ĐÃ XÁC MINH nơi lưu
- iSpring lưu Title vào **tag cấp slide `GENSWF_SLIDE_TITLE`**, trong `ppt/tags/tagN.xml`, gắn với slide qua `<p:custDataLst>`:
  - slide 2: `GENSWF_SLIDE_TITLE=TEST_TITLE_02`
  - slide 3: `GENSWF_SLIDE_TITLE=TEST_TITLE_03`
- Các slide không bị sửa **không có** tag này. Như vậy khi không có tag, iSpring dùng tiêu đề PowerPoint làm mặc định.
- Các slide trong file này không có placeholder tiêu đề PowerPoint, nên giá trị trên chắc chắn không lấy từ slide.
- Tag cấp slide khác do iSpring ghi: `ISPRING_SLIDE_ID_2` (GUID), `GENSWF_SLIDE_UID` (`{GUID}:<pptSlideId>`), `ISPRING_SLIDE_INDENT_LEVEL`, `ISPRING_PLAYER_LAYOUT_TYPE`, `ISPRING_SLIDE_SCENARIO_PROPERTIES`, `GENSWF_ADVANCE_TIME`, `ISPRING_CUSTOM_TIMING_USED`.
- ⇒ Có thể ghi Title tự động bằng tag `GENSWF_SLIDE_TITLE`, qua PowerPoint COM (`Slide.Tags.Add`) hoặc OOXML. **Còn phải kiểm chứng ngược**: tự ghi tag vào một bản sao khác, mở lại trong iSpring, xem Slide Properties hiện đúng Title, rồi đóng và mở lại lần nữa.

### 7.2 Narration audio và video: ĐÃ XÁC MINH cấu trúc
Trong `ISPRING_PRESENTATION_INFO_2` (tag cấp bài):
```xml
<narration>
  <audioTracks>
    <audioTrack duration="23897" muted="false" name="slide002_myna-1-turbo" resource="50995eea"
                slideId="{3B4637E4-…}" startTime="0" stepIndex="0" volume="1">
      <audio channels="2" format="s16" sampleRate="24000"/>
    </audioTrack>
  </audioTracks>
  <videoTracks>
    <videoTrack duration="34968" muted="false" name="01-3" resource="a47b11f4"
                slideId="{BA9E48FE-…}" startTime="0" stepIndex="0" volume="1">
      <video format="yuv420p" frameRate="29.97002997003" height="1080" pixelAspectRatio="1" width="1920"/>
      <audio channels="2" format="fltp" sampleRate="48000"/>
    </videoTrack>
  </videoTracks>
</narration>
```
- `slideId` trùng với `ISPRING_SLIDE_ID_2` của slide tương ứng. `duration` tính bằng ms.
- `GENSWF_ADVANCE_TIME` của slide được iSpring cập nhật bằng thời lượng media (slide 2 = 23.897s, slide 3 = 34.968s). Các slide khác là 0.001.
- **Video narration được hỗ trợ** trên iSpring Suite 11.25, có track riêng `videoTracks` (khác video chèn vào slide). Video giữ track âm thanh riêng (`<audio>` bên trong `videoTrack`).
- File media **không nằm trong PPTX**: chúng ở thư mục dự án `…\1. LESSON-1-THE-ENVIRONMENT - Copy\` (theo `ISPRING_RESOURCE_FOLDER`). Thư mục này chưa được gửi, nên **cấu trúc `video2\<id>\info.xml` và `presentations2.xml` cho video vẫn chưa xác minh**.

### 7.3 Thư mục dự án: ĐÃ XÁC MINH (người dùng gửi bản nén)
```
1. LESSON-1-THE-ENVIRONMENT - Copy\
  uuid                      = {0FF12BAD-…}  (trùng ISPRING_UUID)
  presentations.xml         = <presentations version="7"/>
  presentations2.xml        = <presentation src="…pptx"><resource src="audio2\50995eea"/><resource src="video2\a47b11f4"/></presentation>
  audio2\50995eea\info.xml  → ..\files\5e798511.wav, duration 23897 ms
  audio2\files\5e798511.wav   (PCM s16le, 24 kHz, stereo, 23.897 s)
  video2\a47b11f4\info.xml  → ..\files\03ec4fc2.mp4, duration 34968 ms
  video2\files\03ec4fc2.mp4   (H.264 1920x1080 + AAC 48 kHz, 34.968 s, giữ nguyên định dạng MP4)
  playlists\info.xml, quiz\, interactions\, scenarios\, desktop.ini, project.ico
```
`info.xml` của audio và video có **cùng một cấu trúc `mediaClip`**:
```xml
<mediaClip denoised="false" endTrimDuration="0" startTrimDuration="0" version="1">
  <files><file id="1" path="..\files\<hex>.<ext>"/></files>
  <dataChunks><fileChunk fileId="1"><range duration="<ms>" startTime="0"/></fileChunk></dataChunks>
</mediaClip>
```
Liên kết: `audioTrack/videoTrack@resource` (PPTX) = tên thư mục `audio2\<id>` / `video2\<id>` = `presentations2.xml/resource@src`. Audio được chuyển thành WAV, video MP4 được giữ nguyên định dạng.

### 7.4 Kết luận Giai đoạn 1
| Câu hỏi | Kết luận |
|---|---|
| Ghi tự động Title Slide Properties | **Khả thi**: tag `GENSWF_SLIDE_TITLE` cấp slide. Đã xác minh nơi lưu; chưa kiểm chứng ghi ngược. |
| Đưa audio vào Narration | **Khả thi**: `audioTrack` trong INFO_2 + `audio2\<id>\info.xml` + WAV + `presentations2.xml` + `GENSWF_ADVANCE_TIME`. Đã xác minh cấu trúc; chưa kiểm chứng ghi ngược. |
| Đưa video vào Narration | **Khả thi**: cấu trúc tương tự với `videoTrack` + `video2`. Đã xác minh cấu trúc; chưa kiểm chứng ghi ngược. |

Rủi ro: đây là định dạng nội bộ, không có tài liệu chính thức, có thể đổi khi nâng cấp iSpring. Phần mềm cần kiểm tra phiên bản (`ISPRING_PROJECT_VERSION=9.3`, iSpring 11.25), luôn làm trên bản sao, và giữ UI Automation làm phương án dự phòng.

### 7.5 Bước tiếp theo đề xuất (Giai đoạn 2–3, chờ duyệt)
Viết một script nhỏ, tự ghi Title + 1 audio + 1 video vào **một bản sao mới** của bài LESSON-1 (không đụng file gốc). Sau đó người dùng mở bản đó trong iSpring, kiểm tra Slide Properties và Narration Editor, đóng và mở lại lần nữa để xác nhận.

## 8. Kết quả ghi ngược (Giai đoạn 2–3), 09/12/2026 [XM]

Claude dùng script `giai-doan-2-3/make_test.py` (Python, ghi trực tiếp OOXML và thư mục dự án, không dùng iSpring/PowerPoint) để tạo bản sao mới `1. LESSON-1-THE-ENVIRONMENT - AUTO_TEST`:
- Slide 4: `GENSWF_SLIDE_TITLE` = "AUTO_04 Tiêu đề tự động – Môi trường" + audioTrack (23.897 s).
- Slide 5: `GENSWF_SLIDE_TITLE` = "AUTO_05 Tiêu đề tự động – Video" + videoTrack (34.968 s).
- Cập nhật `GENSWF_ADVANCE_TIME`, `advTm` của transition, `ISPRING_UUID` mới, đường dẫn dự án, `presentations2.xml`, `audio2/video2\<id>\info.xml`.

**Người dùng xác nhận iSpring Suite 11.25 hiển thị đúng Title trong Slide Properties và đúng Audio/Video trong Narration** của file AUTO_TEST.

⇒ Hai câu hỏi ưu tiên đều có câu trả lời **CÓ**: ghi tự động Title vào Slide Properties và đưa cả audio lẫn video vào Narration, bằng cách ghi định dạng lưu trữ của iSpring (không cần API, không cần UI Automation).

Ghi chú: Title tiếng Việt có dấu được hiển thị đúng. Cần tiếp tục kiểm tra trong giai đoạn phát triển: nhiều clip trên một slide (startTime > 0), audio + video cùng slide, MP3/M4A (iSpring tự chuyển sang WAV khi nhập tay; app nên chuyển bằng FFmpeg), và kiểm tra lại sau mỗi lần nâng cấp iSpring.
