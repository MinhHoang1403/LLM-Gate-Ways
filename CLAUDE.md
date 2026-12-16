# LLM Gateway: hướng dẫn cho Claude

## Quy tắc bắt buộc

@rules.md

Đọc và làm theo `rules.md` trong mọi lần làm việc. Nếu yêu cầu mới mâu thuẫn với quy tắc, hỏi chủ dự án trước khi làm.

## Dự án là gì

Gateway trung gian viết bằng Rust:

1. website (qua widget nhúng 1 dòng `<script>` hoặc backend gọi API) gửi câu hỏi kèm model và mức suy luận;
2. gateway chuyển sang **Gemini API** (bằng API key, không dùng cookie gemini.google.com);
3. Gemini tự tìm trong **tài liệu của shop lưu trên File Search store của Google** để trả lời, kèm trích dẫn file;
4. tài liệu không có thông tin thì tìm web (Google Search) hoặc xin lỗi kèm liên hệ;
5. gateway trả câu trả lời + nguồn về website.

Mục tiêu hiện tại: **MVP demo làm trong 1 ngày**.

Repo GitHub: https://github.com/MinhHoang1403/LLM-Gate-Ways (nhánh chính `main`).

## Tài liệu tham chiếu

| File | Dùng khi |
|---|---|
| `docs/ke-hoach-llm-gateway.md` | **Kế hoạch MVP, nguồn sự thật chính.** Đọc mục liên quan trước khi làm mỗi phần |
| `docs/ke-hoach-san-pham-day-du.md` | Kế hoạch sản phẩm đầy đủ. Chỉ tham khảo, không làm khi chưa được yêu cầu |
| `rules.md` | Quy tắc làm việc |

Mục quan trọng trong kế hoạch MVP: 6 (request/response Gemini, bảng trường đã/chưa xác nhận ở 6.6) · 7 (script tài liệu) · 8 (gateway Rust, API, luồng xử lý) · 9 (widget) · 10 (lịch theo giờ) · 11 (kịch bản demo, tiêu chí hoàn thành).

## Cấu trúc

```text
gateway/            Rust (axum): src/, config.toml, prompts/, static/widget.js, tests/fixtures/
scripts/docs.py     Python: tạo store, nạp/liệt kê/xóa tài liệu trên File Search
eval/               Python: bộ câu hỏi thử, prompt chấm điểm, script chấm
tai-lieu-shop/      Tài liệu (giả) của shop để nạp lên store
demo/               Trang web giả nhúng widget, ví dụ backend gọi API
docs/               Kế hoạch
```

Nơi để những thứ hay phải chỉnh (không viết cứng trong code):

- Prompt: `gateway/prompts/*.md`, `eval/prompts/judge.md`
- Model, mức suy luận, bật/tắt tính năng, tên shop, từ khóa cấm: `gateway/config.toml`
- Khóa bí mật: `gateway/.env` (mẫu ở `.env.example`, không commit)

## Lệnh

```powershell
cd gateway; cargo run --release                       # chạy gateway tại http://localhost:8080
cd gateway; cargo test                                # test (dùng dữ liệu mẫu trong tests/fixtures)
cd gateway; cargo fmt; cargo clippy -- -D warnings    # định dạng, kiểm tra code
cd scripts; pip install -r requirements.txt           # cài thư viện Python
cd demo; python -m http.server 5500                   # trang demo tại http://localhost:5500
cd eval; python run_eval.py                           # chạy bộ câu hỏi thử
```

## Tiến độ

Trạng thái: ✅ xong · 🔄 đang làm · ⬜ chưa làm. Cập nhật sau mỗi phần việc.

| # | Phần việc (theo kế hoạch mục 10) | Trạng thái | Ghi chú |
|---|---|---|---|
| 0 | Khung dự án, `CLAUDE.md`, `rules.md`, `.gitignore` | ✅ | Các file code mới có chú thích mô tả, chưa có logic |
| 0a | Chuẩn bị môi trường: cài Rust, cấu hình Git, tạo API key | 🔄 | Git xong (repo GitHub đã nối); Rust chưa cài; chưa có API key |
| 0b | Tài liệu shop (5–10 file) trong `tai-lieu-shop/` | ⬜ | |
| 0c | 40 câu hỏi + đáp án trong `eval/questions.csv` | ⬜ | |
| 1 | Giờ 1: API key, `docs.py`, nạp tài liệu, gọi thử, lưu `tests/fixtures/`, đóng các điểm ở mục 6.6 | ⬜ | |
| 2 | Giờ 2: `config.rs`, `provider.rs`, `gemini.rs` + test | ⬜ | |
| 3 | Giờ 3: `chat.rs`, `history.rs`, `api_types.rs`, `main.rs` | ⬜ | |
| 4 | Giờ 4: xử lý lỗi, timeout, log, `backend-demo.ps1` | ⬜ | |
| 5 | Giờ 5–6: `widget.js`, trang demo | ⬜ | |
| 6 | Giờ 7: `run_eval.py`, chạy bộ câu hỏi, sửa tài liệu/prompt | ⬜ | |
| 7 | Giờ 8: nhúng web thật qua cloudflared, `README.md`, video demo | ⬜ | |

### Điểm chưa xác nhận (kế hoạch mục 6.6)

Đóng từng điểm bằng lời gọi thật ở giờ 1, ghi kết quả vào đây:

- [ ] `system_instruction` được API chấp nhận
- [ ] `generation_config.max_output_tokens` đúng vị trí
- [ ] `store: false` được chấp nhận
- [ ] Mã model thật (`GET /v1beta/models`) và mức suy luận mỗi model hỗ trợ
- [ ] Google Search chạy ở gói miễn phí không
- [ ] Trích dẫn file có xuất hiện khi stream không (không chặn MVP)

## Nhật ký

Ghi ngắn mỗi phần việc: ngày, đã làm gì, quyết định gì, lỗi gì còn lại.

- **16/12/2026** · Tạo khung dự án theo kế hoạch mục 8.1. Viết `rules.md` từ bộ quy tắc của chủ dự án. Đổi tên `ke-hoach-llm-gateway-day-du-v2.md` → `docs/ke-hoach-san-pham-day-du.md` và `docs-mau/` → `tai-lieu-shop/` (quy tắc 1.4, tránh nhầm với `docs/`). Prompt tách ra `gateway/prompts/` (quy tắc 1.5).
- **16/12/2026** · Tạo repo GitHub `MinhHoang1403/LLM-Gate-Ways` (Public), nối `origin`, push commit đầu tiên lên `main`.
