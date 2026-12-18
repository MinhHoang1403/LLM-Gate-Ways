# LLM Gateway: hướng dẫn cho Claude

## Quy tắc bắt buộc

@rules.md

Đọc và làm theo `rules.md` trong mọi lần làm việc. Nếu yêu cầu mới mâu thuẫn với quy tắc, hỏi chủ dự án trước khi làm.

## Dự án là gì

Trang chat giống ChatGPT/Claude/Gemini, người dùng chọn model và mức suy luận của Gemini, hỏi theo hai chế độ:

- **Tài liệu:** Gemini tự tìm trong tài liệu lưu trên **các File Search store của Google** (tìm trong mọi kho đang bật cùng lúc; người dùng tự tạo kho, nạp tài liệu trên trang Tài liệu), trả lời kèm nguồn; không có thì tìm web (nếu bật) hoặc báo không có thông tin.
- **Chat tự do:** chat thẳng với Gemini, có thể bật tìm web.

Kết nối Gemini bằng **API key** (không dùng cookie gemini.google.com, không dùng Gems).

**Có đăng nhập, cửa hàng (workspace), phân quyền** (`docs/ke-hoach-dang-nhap-phan-quyen.md`): admin chính duy nhất (tạo bằng `python -m app.cli tao-admin-chinh`), admin cửa hàng, nhân viên, tài khoản thường tự đăng ký (chỉ Chat tự do), khách dùng thử (tự tạo khi chưa đăng nhập, cửa hàng riêng + kho mẫu chỉ đọc, tự xóa sau 3 ngày không dùng; mục 12). Dữ liệu tách theo cửa hàng ở 5 lớp, có Postgres RLS (api kết nối bằng `llm_app`). Chưa có HTTPS nên cổng `web` vẫn chỉ mở trên `127.0.0.1:8080`.

Bốn khối, chạy bằng Docker Compose:

| Khối | Công nghệ | Vai trò |
|---|---|---|
| `web/` | React + TypeScript + Vite, Tailwind, shadcn/ui, assistant-ui; Caddy | Giao diện chat, trang tài liệu; chuyển `/api/*` sang api |
| `api/` | FastAPI (Python), SQLAlchemy, Alembic, httpx, google-genai | Hội thoại, tin nhắn, tài liệu; gọi core và chuyển tiếp SSE |
| `core/` | Rust (axum, tokio, reqwest) | Lõi gọi Gemini: docs → web/none, stream, token; **không lưu gì** |
| `db` | PostgreSQL | Dữ liệu (chỉ api được ghi) |

Mục tiêu hiện tại: **MVP**, ước tính 4–5 ngày làm việc.

Repo GitHub: https://github.com/MinhHoang1403/LLM-Gate-Ways (nhánh chính `main`).

## Tài liệu tham chiếu

| File | Dùng khi |
|---|---|
| `docs/ke-hoach-llm-gateway.md` | **Kế hoạch MVP, nguồn sự thật chính.** Đọc mục liên quan trước khi làm mỗi phần |
| `docs/ke-hoach-dang-nhap-phan-quyen.md` | Đăng nhập, workspace, phân quyền (đã làm; mục 11 ghi chỗ khác thiết kế) |
| `docs/ke-hoach-san-pham-day-du.md` | Kế hoạch sản phẩm đầy đủ. Chỉ tham khảo, không làm khi chưa được yêu cầu |
| `rules.md` | Quy tắc làm việc |

Mục quan trọng trong kế hoạch MVP:

- 1 kiến trúc
- 4 độ chính xác, bộ câu hỏi thử
- 6 Gemini API (6.6 điểm chưa xác nhận)
- 7 core: hợp đồng `POST /answer` ở 7.3, luồng ở 7.4
- 8 api: route ở 8.3, bảng ở 8.4
- 9 web
- 10 Docker, các bước
- 11 kịch bản demo, tiêu chí hoàn thành

## Cấu trúc

```text
compose.yaml, .env.example   chạy cả hệ thống; .env ở thư mục gốc (không commit)
core/                        Rust: src/, config.toml, prompts/, tests/fixtures/, Dockerfile
api/                         FastAPI: app/ (routers/, services/), alembic/, tests/, pyproject.toml, Dockerfile
web/                         React: src/ (tạo ở bước 3 bằng Vite), Caddyfile, Dockerfile
eval/                        Python: questions.csv, prompts/judge.md, run_eval.py
tai-lieu-shop/               Tài liệu mẫu để thử chế độ Tài liệu (Thời Trang Mây, Markdown)
tai-lieu-dien-may/           Tài liệu mẫu nhiều định dạng (Điện Máy Ánh Sao, 3 kho), CAU-HOI-THU.md, script sinh
docs/                        Kế hoạch
```

Hợp đồng giữa các khối (đổi một bên phải đổi bên kia):

- core ↔ api: `core/src/api_types.rs` ↔ `api/app/schemas.py`, `api/app/services/core_client.py` (kế hoạch 7.3)
- api ↔ web: `api/app/schemas.py` ↔ `web/src/lib/api.ts` (kế hoạch 8.3)

Nơi để những thứ hay phải chỉnh (không viết cứng trong code):

- Prompt: `core/prompts/*.md`, `eval/prompts/judge.md`
- Model, mức suy luận, bật/tắt tìm web, từ khóa cấm, tên trợ lý: `core/config.toml`
- Khóa bí mật (Gemini API key, mật khẩu Postgres, `APP_DB_PASSWORD`, tài khoản eval), số lượt lịch sử, giới hạn số câu theo vai: `.env` (mẫu `.env.example`)
- Kho tài liệu: tạo, bật/tắt, xóa trên trang Tài liệu (bảng `stores`), không cấu hình trong `.env`

## Làm giao diện (khối web)

Mọi việc giao diện (thiết kế, dựng, chỉnh, rà soát) **bắt buộc dùng 2 skill**:

1. `ui-ux-pro-max`: chọn phong cách, bảng màu, font, quy tắc UX, hướng dẫn cho React + Tailwind + shadcn/ui **trước khi** viết giao diện.
2. `impeccable`: dựng và đánh bóng giao diện, rồi rà soát (bố cục, chữ, màu, trạng thái rỗng/lỗi/đang tải, trợ năng, hiển thị trên điện thoại) **sau khi** viết.

Kết quả chọn (màu, font, khoảng cách) ghi vào `web/DESIGN.md` để các lần sau dùng lại, không chọn lại từ đầu.

## Lệnh

```powershell
docker compose up --build                             # chạy cả hệ thống tại http://localhost:8080
docker compose watch                                  # khi phát triển: sửa code tự cập nhật container
docker compose logs -f api core                       # xem log
docker compose exec -it api python -m app.cli tao-admin-chinh      # tạo admin chính (một lần)
docker compose exec -it api python -m app.cli dat-lai-mat-khau admin # đặt lại mật khẩu
cd core; cargo test; cargo fmt; cargo clippy -- -D warnings
cd api; uv run pytest; uv run ruff check .
cd web; npm run dev; npm run build
cd eval; uv run run_eval.py                           # chạy bộ câu hỏi thử
docker image prune                                    # dọn image treo; bản dự phòng: README mục 8
```

## Môi trường máy phát triển (Windows)

Cài ở mức hệ thống, dùng chung cho mọi dự án:

| Công cụ | Phiên bản | Ghi chú |
|---|---|---|
| Rust (rustup, cargo, clippy, rustfmt) | rustc 1.100.1, toolchain `stable-x86_64-pc-windows-msvc` | `%USERPROFILE%\.cargo\bin` |
| Visual Studio Build Tools 2026 (C++) | 18.13 | Rust trên Windows cần để liên kết file chạy |
| Python | 3.12.10 | `C:\Program Files\Python312`, mặc định cho `python` và `py` |
| uv | 0.12.15 | Quản lý môi trường Python của dự án (`api/.python-version` = 3.12) |
| Node.js / npm | 24.19 / 11.17 | |
| Docker | 29.10 | |
| Git | 2.55 | |

## Tiến độ

Trạng thái: ✅ xong · 🔄 đang làm · ⬜ chưa làm. Cập nhật sau mỗi phần việc. Mỗi bước làm trên nhánh `feature/...`, xong merge vào `main`.

| Bước | Phần việc (kế hoạch mục 10.2) | Trạng thái | Ghi chú |
|---|---|---|---|
| – | Khung dự án 4 khối, `CLAUDE.md`, `rules.md`, `compose.yaml` | ✅ | File code chỉ có chú thích mô tả, chưa có logic; Dockerfile mới ghi cách build |
| – | Repo GitHub, Git | ✅ | |
| 0 | Cài công cụ; API key; tạo store, nạp tài liệu mẫu; gọi thử, lưu `core/tests/fixtures/`; đóng điểm 6.6 | ✅ | Store `thoitrangmay` có 6 tài liệu; fixtures docs, docs-stream, chat-stream, lỗi. Google Search bị 429 ở gói miễn phí |
| 0b | Tài liệu mẫu (5–10 file) trong `tai-lieu-shop/` | ✅ | 6 file shop thời trang giả lập "Thời Trang Mây" |
| 0c | 40 câu hỏi + đáp án trong `eval/questions.csv` | ✅ | 25 tài liệu, 5 hỏi tiếp, 7 ngoài tài liệu, 3 bị chặn |
| 1 | core: config, provider, gemini + test, answer, route | ✅ | 23 test qua, clippy sạch; gọi thật: docs, hỏi tiếp, hỏi lại, không có, chặn, chat stream đúng; tìm web báo lỗi 429 rõ ràng |
| 2 | api: config, db, models + migration, routers, core_client, file_search | ✅ | 18 test qua (SQLite + lõi giả lập), ruff sạch; file_search đọc store thật. Chạy với Postgres + core thật kiểm ở bước 4 |
| 3 | web: Vite, Tailwind, shadcn/ui, assistant-ui; trang chat, trang tài liệu | ✅ | tsc, eslint sạch, build được; thử thật trên trình duyệt với core + api (SQLite tạm): hỏi tài liệu, hỏi nối tiếp, tạo lại, dừng, lỗi 429 + Thử lại, trang Tài liệu, điện thoại. Thiết kế ở `web/DESIGN.md` |
| 4 | Dockerfile ×3, `compose.yaml` + `develop.watch` | ✅ | `docker compose up --build` chạy đủ 4 khối; migration Postgres tự chạy; thử trên trình duyệt: hỏi tài liệu, chặn, cuộc mới; ngắt giữa chừng lưu `stopped`; key không có trong file giao diện |
| 5 | `run_eval.py`, chạy bộ câu hỏi, chỉnh prompt/tài liệu, `README.md`, dọn image | ✅ | Kết quả: tài liệu 96%, hỏi tiếp 100%, ngoài tài liệu 100%, bị chặn 100% (đều đạt ngưỡng). Không cần chỉnh prompt hay tài liệu |
| – | Sau MVP: báo lỗi Gemini theo nguyên nhân, nhiều kho tài liệu, rà soát toàn hệ thống | ✅ | core 28 test, api 24 test; tsc, eslint, clippy, ruff sạch; thử thật trên trình duyệt. Chi tiết ở Nhật ký |
| – | Quản lý kho trên giao diện (phần 1 của hướng nhúng vào website) | ✅ | core 27 test, api 29 test; thử thật: tạo kho, nạp, hỏi, tắt, đổi tên, xóa. Phần 2–4 (đăng nhập, widget, máy chủ) chưa làm |
| – | Đăng nhập, workspace, phân quyền (phần 2) | ✅ | api 70 test, ruff, tsc, eslint sạch; RLS kiểm trên Postgres thật; hai cửa hàng gọi Gemini thật không lẫn tài liệu; thử trên trình duyệt mọi vai và điện thoại. Phần 3–4 (widget, máy chủ + HTTPS) chưa làm |
| – | Khách dùng thử (cho nhà tuyển dụng thử khi deploy) | ✅ | api 82 test, ruff, tsc, eslint sạch; thử thật: khách tự tạo, hỏi kho mẫu, nạp tệp riêng và hỏi, hai khách cách ly, trang Quản trị ẩn khách, điện thoại |
| – | Rà soát lần ba sau khi có khách dùng thử | ✅ | core 27, api 86 test; clippy, ruff, tsc, eslint, build sạch; thử thật trên Docker và trình duyệt |

### Điểm chưa xác nhận (kế hoạch mục 6.6)

Đóng từng điểm bằng lời gọi thật ở bước 0, ghi kết quả vào đây:

- [x] `system_instruction` được API chấp nhận (16/12/2026)
- [x] `generation_config.max_output_tokens` đúng vị trí
- [x] `store: false` được chấp nhận
- [x] Mã model và mức suy luận: ghi trong `core/config.toml`. Flash-Lite: minimal–high (xhigh 400). 3.8 Flash: không có minimal, xhigh. **3.1 Pro Preview: gói miễn phí hạn mức 0 (429)**, chưa thử được
- [x] Google Search ở gói miễn phí: **không chạy**, trả 429 "exceeded your current quota" trên cả Flash-Lite và 3.8 Flash. Cần gắn thanh toán. Giữ bật (rules 3.2), báo lỗi rõ cho người dùng
- [x] Trích dẫn file khi stream: **có**, ở sự kiện `step.delta` loại `text_annotation_delta` sau toàn bộ chữ (`docs-stream.txt`)
- [x] google-genai 3.10: `documents.list(parent=store)`, `documents.delete(name=..., config={"force": True})`; `upload_to_file_search_store(file, file_search_store_name, config={display_name, mime_type, custom_metadata})` giữ được tên file (`import_file` thì mất tên)
- [x] Nhiều kho (gọi thật 16/12/2026, store thử đã xóa): `file_search_store_names` nhận nhiều store, Gemini trích đúng file ở đúng store (5/5). `metadata_filter` dạng `topic="giao-hang"` (có hay không dấu cách đều được) lọc đúng, lọc sai chủ đề thì trả `[[KHONG_CO]]`; dùng được cùng nhiều store. `response_format` (JSON schema) chạy với Interactions API
- [x] assistant-ui 0.15.40: nạp tin nhắn cũ bằng `useLocalRuntime(adapter, { initialMessages })`; metadata riêng (nguồn, token) gắn ở `metadata.custom`, đọc bằng `useAuiState((s) => s.message.metadata.custom)`

## Nhật ký

Ghi ngắn mỗi phần việc: ngày, đã làm gì, quyết định gì, lỗi gì còn lại.

- **16/12/2026** · Tạo khung dự án ban đầu. Viết `rules.md` từ bộ quy tắc của chủ dự án. Đổi tên `ke-hoach-llm-gateway-day-du-v2.md` → `docs/ke-hoach-san-pham-day-du.md`, `docs-mau/` → `tai-lieu-shop/` (quy tắc 1.4). Prompt tách ra file riêng (quy tắc 1.5).
- **16/12/2026** · Tạo repo GitHub `MinhHoang1403/LLM-Gate-Ways` (Public), nối `origin`, push lên `main`.
- **16/12/2026** · Đổi kiến trúc theo yêu cầu chủ dự án: web React (trang chat giống ChatGPT, bỏ widget và trang shop), api FastAPI, core Rust, PostgreSQL, Docker Compose. `gateway/` → `core/` (bỏ lịch sử hội thoại khỏi core, chuyển sang api; `chat.rs` → `answer.rs`); `scripts/docs.py` → `api/app/services/file_search.py`; bỏ `demo/`. Viết lại kế hoạch MVP (bản 6). Sửa Caddyfile dùng `handle` vì `try_files` chạy trước `reverse_proxy` sẽ đổi `/api/*` thành `/index.html`.
- **16/12/2026** · Cài môi trường hệ thống bằng winget: Visual Studio Build Tools 2026 (C++), Rust qua rustup (1.100.1), Python 3.12.10 (cho mọi người dùng). Dự án chuyển sang Python 3.12 (`requires-python`, `.python-version`, image `python:3.12-slim`). `cargo build`, `cargo clippy -- -D warnings`, `cargo fmt --check` qua trên khung core; sửa lỗi clippy `doc_lazy_continuation` (thêm dòng `//!` trống sau danh sách trong chú thích).
- **16/12/2026** · Tạo `.env` từ `.env.example`: điền GEMINI_API_KEY; sinh ngẫu nhiên APP_PASSWORD, API_KEY, SESSION_SECRET, POSTGRES_PASSWORD (Python `secrets`). `.env` được `.gitignore` bỏ qua. Gọi `GET /v1beta/models` bằng key: thành công, 71 model; 3 model trong `core/config.toml` có thật.
- **16/12/2026** · Bỏ đăng nhập theo yêu cầu chủ dự án: xóa `api/app/routers/auth.py`, `api/app/security.py`; bỏ APP_PASSWORD, API_KEY, SESSION_SECRET khỏi `.env` và `.env.example`; bỏ itsdangerous khỏi kế hoạch; cổng `web` chỉ mở trên `127.0.0.1:8080` để người khác trong mạng không dùng được hạn mức Gemini. Đăng nhập chuyển vào mục "Sau MVP".
- **16/12/2026** · Bước 0: soạn 6 tài liệu giả lập shop "Thời Trang Mây"; tạo File Search store, nạp bằng `upload_to_file_search_store` (có `display_name`, metadata `topic`); gọi thật Interactions API, lưu fixtures; đóng các điểm 6.6. Gemini thỉnh thoảng trả 503 quá tải giữa stream (đã lưu fixture lỗi). Google Search và 3.1 Pro bị 429 ở gói miễn phí.
- **16/12/2026** · Bước 1 (core): viết config, provider, gemini, answer, main. Câu chữ hiển thị và địa chỉ Interactions API đưa vào `config.toml` (`[messages]`, `[gemini]`). reqwest 0.13 đổi tên tính năng TLS, dùng mặc định (rustls). Gemini gói miễn phí giới hạn số lượt mỗi phút: gọi dồn dập sẽ gặp 429. Khi thử bằng curl trong Git Bash phải gửi body từ file UTF-8 (`--data-binary @file`), gõ thẳng tiếng Việt bị sai mã.
- **16/12/2026** · Bước 2 (api): FastAPI 0.168, SQLAlchemy 2.1, google-genai 3.10. SSE bằng `EventSourceResponse` + `ServerSentEvent(raw_data=...)` (giữ nguyên tiếng Việt). Lưu câu trả lời trong `finally` có `anyio.CancelScope(shield=True)` để bấm Dừng vẫn lưu được phần chữ (`status = stopped`). Lịch sử chỉ gửi cặp hỏi–đáp đã `done`. Route SSE kiểm tra hội thoại bằng session riêng để không giữ kết nối Postgres suốt lúc stream. Migration sinh bằng autogenerate có lỗi `Text()` thiếu `sa.`, đã sửa. Khởi động thì đồng bộ bảng documents với store.
- **16/12/2026** · Bước 3 (web):
  - Thư viện: Vite 8, React 19, Tailwind 4, shadcn/ui (radix-nova), assistant-ui 0.15.40, TanStack Query, React Router.
  - TypeScript khóa 6.0 vì typescript-eslint chưa hỗ trợ TS 7; bỏ oxlint của mẫu Vite, dùng eslint theo rules.md.
  - api thêm `regenerate` cho nút Tạo lại: xóa câu trả lời sau câu hỏi cuối, trả lời lại, không lưu câu hỏi trùng (thêm 1 test, tổng 19).
  - Cuộc trò chuyện mới chỉ tạo trên api ở lần gửi đầu; địa chỉ đổi sang `/c/:id` mà giữ runtime để stream không ngắt.
  - Theo yêu cầu chủ dự án: chỉ giao diện sáng nền trắng (bỏ chế độ tối và nút sáng/tối, cập nhật kế hoạch 9.2), viền mảnh, font Be Vietnam Pro (tự đóng gói).
  - Prompt chat thêm: trình bày Markdown, không dùng LaTeX (giao diện không hiển thị công thức).
  - Lỗi đã sửa: đang ở một cuộc vừa tạo, bấm Cuộc trò chuyện mới rồi gửi ngay thì tin nhắn vào cuộc cũ hoặc mất. Nguyên nhân: React Router 8 bọc việc đổi địa chỉ trong `startTransition`, React giữ giao diện cũ (ô nhập của cuộc cũ) tới khi runtime mới dựng xong. Sửa: `<BrowserRouter useTransitions={false}>`. Lúc đầu chẩn đoán nhầm là do cập nhật nóng; tái hiện được trên bản build mới tìm ra nguyên nhân thật.
- **16/12/2026** · Bước 4 (Docker):
  - core: cargo-chef + distroless/cc-debian12:nonroot (53 MB). Lỗi `GLIBC_2.38 not found`: image cargo-chef mặc định là Debian 13 (glibc 2.41), distroless là Debian 12 (glibc 2.36); sửa bằng `latest-rust-1-bookworm` cho tầng build.
  - api: python:3.12-slim + uv (`uv sync --locked --no-dev`), người dùng không phải root, khởi động chạy `alembic upgrade head` rồi uvicorn.
  - web: node build → caddy.
  - `develop.watch`: api chép code rồi khởi động lại; core, web build lại.
  - Thời gian lưu trong Postgres có múi giờ (`Z`), giao diện hiện đúng giờ máy.
- **16/12/2026** · Bước 5 (bộ câu hỏi thử):
  - `eval/run_eval.py` gọi api qua Caddy (như trình duyệt), mỗi câu một cuộc trò chuyện riêng rồi xóa; chấm: `blocked` phải bị chặn, `out` phải là không có/tìm web, `doc`/`followup` phải từ tài liệu, đúng file và Gemini chấm ĐÚNG theo `eval/prompts/judge.md`. Gặp 429 thì chờ 60 giây, hỏi lại bằng `regenerate`.
  - Lần chạy đầu tài liệu 88%: cả 3 câu sai đều do đáp án mẫu đòi chi tiết người hỏi không hỏi (cách là áo lụa, cách phơi áo len) hoặc ghi sai (thành viên Vàng là miễn phí giao hàng mọi đơn, 10.000.000 đồng là điều kiện lên hạng). Sửa đáp án mẫu, không sửa prompt.
  - Lần chạy lại cả 40 câu: tài liệu 96% (1 câu Gemini trả 503 quá tải), hỏi tiếp, ngoài tài liệu, bị chặn đều 100%. `eval/results.csv` không commit.
  - Dọn image: xóa image cargo-chef tải về khi dò lỗi glibc; `docker image prune` không còn image treo.
- **16/12/2026** · Rà soát giao diện (impeccable audit) và yêu cầu mới của chủ dự án:
  - Màu đen trên trắng thay teal; nút thu gọn thanh bên; tên model chính thức (Gemini 3.5 Flash Lite, 3.8 Flash, 3.1 Pro Preview).
  - Sửa: công tắc Tìm web khi tắt gần như vô hình (1,28:1) và không có tên cho trình đọc màn hình; nút Tùy chọn hội thoại không hiện trên điện thoại; điện thoại thiếu nút cuộc mới; bảng Tài liệu tràn trên điện thoại; ô Chủ đề nằm sau vùng thả tệp; chú thích code 4,37:1; khe giữa thanh tên ngôn ngữ và khối code; tiêu đề cắt giữa chữ (api, thêm 2 test).
  - Sửa Caddy: `index.html` không có Cache-Control nên sau khi build lại trình duyệt dùng trang cũ trỏ tới JS đã xóa (trang trắng); file thiếu trong `/assets/` trả `index.html`. Nay `/assets/*` lưu đệm lâu dài, thiếu thì 404; trang dùng `no-cache`.
- **16/12/2026** · Sửa báo lỗi "hết hạn mức" sai nguyên nhân (AI Studio vẫn báo model còn lượt):
  - Nguyên nhân (log core + gọi thật A/B cùng model, cùng câu): tắt Tìm web thì chạy, bật thì 429. Google Search không có hạn mức ở gói miễn phí; chế độ Tài liệu cũng tìm web khi tài liệu không có. 3.1 Pro Preview hạn mức 0. 3.8 Flash hay trả 503 "high demand" nhưng giao diện báo "Không kết nối được".
  - core tách lỗi: `web_search_quota` (429 khi có Google Search), `model_quota` (429 có "limit: 0"), `rate_limited`, `overloaded` (503); câu báo trong `config.toml` có tên model. Gặp 503 tự thử lại 2 lần (1 s, 2 s) theo hướng dẫn của Google (troubleshooting, exponential backoff). Log lỗi ghi thêm model và công cụ. Thêm 2 fixture lỗi thật; core 27 test.
  - api: cột mới `messages.error` (migration `e7adc76531a7`) lưu câu báo lỗi, mở lại hội thoại vẫn thấy đúng nguyên nhân (thay câu chung chung).
  - web: nút sửa nhanh "Tắt Tìm web và thử lại", "Dùng model mặc định và thử lại" (chỉ hiện ngay lúc lỗi, không hiện khi mở lại).
  - Còn lại: 3.8 Flash lúc quá tải nặng có thể chờ hết 90 giây rồi báo hết thời gian chờ (câu báo nay nói rõ do quá tải hoặc mức suy luận).
- **16/12/2026** · Thử chọn kho tài liệu (chưa đưa vào code): tạo store thử "nội bộ nhân viên" (2 tài liệu giả lập, đã xóa sau khi thử), 20 câu hỏi. Router (Flash-Lite, suy luận minimal, `response_format` JSON) chọn đúng kho 19/20, thêm ~3,2 giây và ~265 token mỗi câu. Trích đúng file: router rồi tìm 18/20, luôn tìm cả hai kho 19/20. Với 2 kho, router không chính xác hơn mà chậm hơn và tốn gấp đôi lượt gọi; router chọn sai kho thì báo không có (câu "Hoàn tiền tối đa bao nhiêu?"), cần bước dự phòng tìm tất cả kho.
- **16/12/2026** · Nhiều kho tài liệu, chế độ Tài liệu tìm trong tất cả (chủ dự án chọn sau khi thử router):
  - `.env`: `FILE_SEARCH_STORE` đổi thành `FILE_SEARCH_STORES` (cách nhau bằng dấu phẩy; kho đầu là mặc định khi nạp).
  - core: `Tool::FileSearch { stores }` gửi cả danh sách trong `file_search_store_names`; 28 test.
  - api: cột `documents.store` (migration `ace28908c46c`, tài liệu cũ được ghi kho lúc khởi động), `GET /api/documents/stores` (tên hiển thị lấy từ Google), nạp vào kho đã chọn, kho lạ trả 400; đồng bộ tài liệu của mọi kho; 23 test.
  - web: ô chọn Kho và tên kho dưới tên tệp khi có từ hai kho. Lần đầu làm thành cột riêng thì bảng tràn, nút Xóa bị đẩy ra ngoài; đổi thành dòng phụ.
  - Thử thật với kho thử thứ hai (đã xóa sau khi thử): 3 câu hỏi trích đúng file ở đúng kho, nạp vào kho đã chọn, xóa tài liệu, điện thoại không tràn.
- **16/12/2026** · Rà soát toàn hệ thống, dọn dẹp, đồng bộ Docker:
  - Chạy lại toàn bộ: core 28 test, api 24 test, clippy, ruff (api, eval), tsc, eslint, build web, `docker compose config` đều sạch; hợp đồng core ↔ api ↔ web khớp.
  - Sửa: khởi động api chỉ thêm tài liệu mới, không bỏ tài liệu đã mất trên Google (bỏ kho khỏi `.env` thì trang vẫn báo "Sẵn sàng" dù không còn được tìm); nay bỏ tài liệu `ready` không còn trên kho nào (thêm 1 test). `run_eval.py` chỉ hỏi lại khi `rate_limited`, nay hỏi lại cả `overloaded` (503).
  - Dọn: `api/alembic/README` (file mẫu), `web/dist`, bộ đệm pytest/ruff, `eval/results.csv`, 2 hội thoại thử. `core/target` (1,3 GB) chưa xóa được: rust-analyzer của trình soạn thảo đang giữ file (`cargo clean` báo Access is denied).
  - Tài liệu: kế hoạch (phạm vi, mã lỗi 7.3–7.4, route 8.3, bảng 8.4, đồng bộ 8.5), README (nhiều kho, dữ liệu lưu ở đâu, bản dự phòng Docker), CLAUDE.md.
  - Docker: bản đang chạy gắn nhãn `fallback`, build bản mới làm `latest`; mỗi khối còn đúng 2 image. Không đụng image và build cache của dự án khác.
  - Còn lại: file JS của web 1,47 MB (Vite cảnh báo trên 500 KB), chưa chia nhỏ vì chạy trên máy (`127.0.0.1`), tải gần như tức thì.
- **16/12/2026** · Quản lý kho trên giao diện (chủ dự án muốn người không phải lập trình viên tự tạo kho, nạp tài liệu rồi hỏi, không sửa `.env` hay khởi động lại):
  - Đề xuất 4 phần cho mục tiêu nhúng vào website bán hàng: (1) quản lý kho trên giao diện, (2) đăng nhập và phân vai, (3) widget nhúng + kho cho khách / nội bộ + giới hạn tốc độ, (4) máy chủ thật, HTTPS, gói Gemini trả phí. Chủ dự án chọn làm phần 1 trước.
  - Bỏ `FILE_SEARCH_STORES` (khỏi `.env`, `.env.example`, `compose.yaml`). Kho lưu bảng `stores` (migration `30786519eb2b`); route `/api/stores` (tạo trên Google, đổi tên, bật/tắt, xóa kèm tài liệu); bỏ `GET /api/documents/stores`.
  - core không giữ danh sách kho: `POST /answer` nhận `stores` (api gửi các kho đang bật mỗi câu hỏi), nên tạo hay tắt kho có hiệu lực ngay. Câu `no_store` hướng người dùng vào trang Tài liệu.
  - Nâng cấp: bảng `stores` trống thì lúc khởi động api nhận mọi kho đã có trên Google của API key (đã chạy: nhận kho `thoi-trang-may` cùng 6 tài liệu).
  - web: mục Kho tài liệu (`components/documents/StoreManager.tsx`); chưa có kho thì ẩn vùng tải tệp.
  - Lỗi đã sửa khi thử: chọn Đổi tên thì ô nhập không nhận con trỏ vì menu Radix trả con trỏ về nút `…` (nút vẫn còn); chặn bằng `onCloseAutoFocus` và tự đặt con trỏ. Lưu ý khi thử: khung trình duyệt chạy nền chỉ chạy xong hiệu ứng đóng menu khi chụp màn hình, kiểm bằng script ngay sau đó dễ báo sai; bấm theo tọa độ trong khung bị co dễ trượt, nên bấm theo tham chiếu phần tử.
  - Thử thật: tạo kho "Nội bộ nhân viên (thử)", nạp sổ tay nhân viên giả lập, hỏi "bao nhiêu ngày phép" trả lời đúng file ngay; tắt kho thì báo không có; đổi tên; xóa qua hộp xác nhận (Google chỉ còn kho `thoi-trang-may`); kho chính vẫn trả lời đúng; điện thoại không tràn.
- **16/12/2026** · Nghiên cứu và thiết kế đăng nhập, workspace, phân quyền (`docs/ke-hoach-dang-nhap-phan-quyen.md`, chưa code): admin chính duy nhất (tạo bằng lệnh), admin workspace do admin chính bổ nhiệm, nhân viên, tài khoản thường tự đăng ký. Tách dữ liệu 5 lớp: workspace lấy từ phiên, truy vấn lọc theo workspace (khác workspace trả 404), RLS Postgres với tài khoản `llm_app` không phải superuser (hiện api dùng superuser nên RLS sẽ vô hiệu nếu không đổi), Gemini chỉ nhận kho của workspace, tải lại trang khi đổi tài khoản. Nguồn: OWASP (Password Storage, Session, CSRF, Authentication, Multi-Tenant, IDOR, Authorization), NIST 800-63B-4, FastAPI (pwdlib). Phát hiện: đồng bộ lúc khởi động đang tự nhận mọi kho trên Google, phải đổi sang mục "Chưa gán" khi có workspace. 5 điểm chờ chủ dự án quyết định (mục 10).
- **17/12/2026** · Đăng nhập, workspace, phân quyền (nhánh `feature/dang-nhap-phan-quyen`; chủ dự án duyệt 5 điểm theo đề xuất: khách không chat, tài khoản thường Chat tự do 30 câu/24 giờ, mật khẩu ≥ 15 ký tự, chỉ admin xóa cả kho, có RLS):
  - api: bảng `users`, `sessions`, `workspaces`, `audit_logs` (migration `b6f1c2d9a7e4`, tự tạo workspace "Thời Trang Mây" chứa kho cũ); mật khẩu Argon2id (pwdlib); phiên lưu băm SHA-256 của mã 256 bit trong cookie HttpOnly; chống CSRF (Sec-Fetch-Site/Origin + mã riêng mỗi phiên); khóa 15 phút sau 10 lần sai; giới hạn theo IP; route `/api/auth/*`, `/api/admin/*`; lệnh `app.cli` (`chuan-bi-db`, `tao-admin-chinh`, `dat-lai-mat-khau`). Kho lạ trên Google vào "Chưa gán" thay vì tự nhận.
  - RLS: api dùng tài khoản `llm_app` (không superuser, không BYPASSRLS), đặt `app.user_id`, `app.workspace_id` mỗi giao dịch (`after_begin`); việc hệ thống (CLI, đồng bộ, nạp tệp nền, route admin) dùng `OwnerSession`. Kiểm bằng psql: chưa đặt phạm vi thì 0 dòng, ghi sang workspace khác bị chặn.
  - web: khối tài khoản cuối thanh bên, hộp thoại Đăng nhập/Đăng ký (tự đăng nhập sau đăng ký), màn hình khách, hộp thoại bắt buộc đổi mật khẩu tạm, trang `/quan-tri` (tài khoản, cửa hàng, kho chưa gán, nhật ký), chọn workspace cho admin chính, Tài liệu theo cửa hàng.
  - Lỗi tìm và sửa khi thử trên trình duyệt: (1) gửi form lỗi không đưa con trỏ vào ô sai: tìm `aria-invalid` ngay trong lúc xử lý sự kiện, khi React chưa vẽ lại; nay tìm trong `requestAnimationFrame`. (2) Tài khoản mật khẩu tạm: thanh bên báo "Không tải được danh sách" sau hộp thoại vì api trả 403; nay chỉ dựng hộp thoại. (3) Tài khoản chưa thuộc cửa hàng bị ghi đè lựa chọn chế độ đã lưu sang Chat tự do; nay chỉ đổi giá trị đang dùng (`setDocsAvailable`), không ghi đè. (4) Thanh tab trang Quản trị: hiện thanh cuộn dọc (`overflow-x-auto` kéo theo trục dọc, tab cao hơn khung 1px) và trên điện thoại tab đang chọn bị che; nay lưới 2 cột trên màn hẹp. (5) Gợi ý tên đăng nhập ở form tạo tài khoản thiếu "gạch ngang"; gom quy tắc vào `lib/auth.ts`. (6) Số câu đã hỏi không cập nhật sau mỗi câu trả lời; nay làm mới `ME_KEY`.
  - Tài khoản đang có: `admin` (admin chính), `nv_may`, `eval_bot` (nhân viên Thời Trang Mây). Tài khoản và cửa hàng thử đã xóa sau khi thử.
- **17/12/2026** · Rà soát toàn hệ thống lần hai (đọc lại mã api, core, web; hợp đồng giữa các khối; log; eval 2 câu đúng; thử thật trên Postgres và trình duyệt). Lỗi tìm thấy và đã sửa, mỗi lỗi có test tái hiện (bỏ bản sửa thì test báo lỗi):
  - Giới hạn số câu lách được: đếm từ `messages`, nên xóa hội thoại thì về 0, bấm Tạo lại không tính. Nay bảng `usage_events` (migration `c3a8e1f4b2d7`, RLS theo người dùng, chép sẵn câu hỏi 24 giờ qua), mỗi lần gửi kể cả Tạo lại ghi một dòng, dòng quá 24 giờ tự xóa. Thử thật: gửi + Tạo lại = 2, xóa hội thoại vẫn 2; `llm_app` không phạm vi thấy 0 dòng.
  - Kho bị xóa thẳng trên AI Studio vẫn nằm trong bảng: đọc tài liệu của kho đó trả 404 làm hỏng cả lần đồng bộ lúc khởi động, và chế độ Tài liệu vẫn gửi tên kho cho Gemini. Nay đồng bộ bỏ kho (cùng tài liệu) không còn trên Google.
  - Xóa tài liệu đã mất trên Google báo lỗi 502 mãi, không bỏ được dòng; nay 404 coi như đã xóa (giống xóa kho).
  - Xóa hội thoại trong lúc đang trả lời: lưu câu trả lời lỗi khóa ngoại; nay bỏ qua.
  - Admin chính đổi mật khẩu: kết quả trả về mất workspace đang chọn (phiên vẫn giữ); nay trả đúng.
  - Web: hai tab cùng trình duyệt, tab kia đăng nhập tài khoản khác thì tab này vẫn hiện người cũ nhưng nạp dữ liệu người mới. Nay đọc lại `/me` mỗi lần quay lại tab và khi gặp 401/403, người hay cửa hàng đổi thì tải lại trang (thử thật: gửi câu hỏi ở tab cũ → tải lại thành tài khoản mới, không tạo hội thoại nhầm).
  - Dọn: bộ đệm pytest, ruff, `__pycache__`, `eval/results.csv`. `core/target` vẫn chưa xóa được (rust-analyzer của trình soạn thảo giữ file). Image `fallback` gắn cho bản đã kiểm này.
- **17/12/2026** · Theo yêu cầu chủ dự án: hạ độ dài mật khẩu tối thiểu xuống 11 (`PASSWORD_MIN_LENGTH=11` trong `.env`, áp dụng cho mọi tài khoản; mặc định trong code vẫn 15, thêm dòng mẫu vào `.env.example`). Xóa admin chính `admin` (hội thoại của nó chuyển sang chưa có chủ trước khi xóa), tạo admin chính mới `admin14` bằng `app.cli tao-admin-chinh` (nhận lại 1 hội thoại cũ, ở cửa hàng Thời Trang Mây). Đã thử đăng nhập qua cổng 8080. Tài khoản hiện có: `admin14` (admin chính), `nv_may`, `eval_bot`.
- **17/12/2026** · Bộ tài liệu thử cho cửa hàng "Cửa hàng thiết bị điện tử" (chủ dự án tạo cửa hàng, 2 tài khoản, 3 kho):
  - `tai-lieu-dien-may/`: 13 tài liệu giả lập "Điện Máy Ánh Sao" (hãng, model, địa chỉ đều bịa để Gemini không trả lời bằng kiến thức sẵn có): 5 Word, 3 PDF, 4 Excel, 1 CSV; khoảng 130 sản phẩm, 20 trung tâm bảo hành, chính sách đổi trả, bảo hành, trả góp. `tao_tai_lieu.py` sinh lại (python-docx, openpyxl, reportlab qua `uv run`), cùng `CAU-HOI-THU.md` 38 câu kèm đáp án.
  - Lỗi tìm thấy khi nạp: 10/13 tệp báo Lỗi. Nguyên nhân (gọi thật với kho thử tạm, đã xóa): `upload_to_file_search_store` chỉ nhận PDF, text, Markdown, HTML; từ chối CSV, JSON, Word, Excel (400 "MIME type must be in a valid type/subtype format"), dù trang Tài liệu ghi nhận Word. Ngoài ra image python-slim không có bảng kiểu tệp nên .docx/.xlsx còn bị gán `application/octet-stream`. Đường `files.upload` + `import_file` nhận Word, Excel nhưng mất tên tệp (thẻ nguồn hiện mã vô nghĩa).
  - Sửa: `api/app/services/convert.py` đổi Word, Excel, CSV sang Markdown trước khi nạp (mỗi dòng bảng kèm tên cột, số tiền viết 22.990.000), giữ tên tệp gốc; định dạng chưa hỗ trợ báo 400 ngay khi tải lên. Thêm python-docx, openpyxl vào api; 6 test mới (api 70 test).
  - Nạp đủ 13 tệp vào 3 kho (tất cả Sẵn sàng). Hỏi thật 19 câu (tắt Tìm web): 17 đúng, trích đúng file; 2 câu cần ghép hai tài liệu chỉ đúng một nửa (giới hạn tìm đoạn của File Search); câu ngoài tài liệu đều báo không có. Gemini có lúc đọc sai mã sản phẩm (ghi DT17 thay vì DT16) dù tên, thông số đúng.
- **18/12/2026** · Khách dùng thử (nhánh `feature/che-do-khach`; chủ dự án muốn deploy, để vào CV cho nhà tuyển dụng thử; chọn: mỗi khách một cửa hàng riêng, kho mẫu chỉ đọc, giới hạn vừa phải, cho bật Tìm web):
  - api: cột `users.is_guest`, `workspaces.is_guest`, `workspaces.is_demo` (migration `d5b2e7a1c9f3`); vai `guest`; `POST /api/auth/guest`; `services/guests.py` (tạo khách, kho mẫu, giới hạn, tự dọn mỗi giờ trong `lifespan`); chế độ Tài liệu của khách gửi thêm kho đang bật của cửa hàng mẫu; `GET /api/documents/demo`; Quản trị ẩn khách, thêm bật/tắt kho mẫu (nhật ký `bat_kho_mau`). Giới hạn trong `.env` (`ALLOW_GUESTS`, `DAILY_MESSAGES_GUEST`, `GUEST_*`, mẫu ở `.env.example`). 12 test mới (api 82 test).
  - web: chưa đăng nhập thì tự tạo khách (`useGuestStart`), khối tài khoản của khách, câu gợi ý theo kho mẫu, trang Tài liệu "của bạn" có giới hạn và mục Tài liệu mẫu, nhãn và mục menu kho mẫu ở trang Quản trị.
  - Lỗi tìm và sửa khi thử: dòng gợi ý vùng tải lên vẫn ghi 100 MB với khách; thẻ tài liệu mẫu tràn ngang 13px trên điện thoại (ô lưới không co nhỏ hơn tên tệp dài, thêm `min-w-0`).
  - Thử thật: bật kho mẫu cho "Cửa hàng thiết bị điện tử"; khách hỏi "Điện thoại nào pin lớn nhất?" trả lời đúng từ `bang-gia-dien-thoai-may-tinh-bang.xlsx`; tạo kho, nạp tệp giả lập, hỏi đúng từ tệp của mình; khách thứ hai không thấy kho, tệp; khách bị 403 ở Quản trị; đăng nhập admin từ trạng thái khách. Khách và kho thử đã xóa bằng chính hàm dọn (kho trên Google đã mất).
  - Ghi nhận: cửa hàng "Thời Trang Mây", `nv_may`, `eval_bot` đã được admin xóa lúc 17/12 03:32 (nhật ký), nên `EVAL_USERNAME` trong `.env` không còn dùng được. Tài khoản hiện có: `admin14`, `minhhoang14`, `nvsale_1`.
  - Còn lại: giới hạn số File Search store mỗi dự án chưa xác nhận; tài khoản thường tự đăng ký vẫn chỉ Chat tự do trong khi khách có cả Tài liệu; Tìm web ở gói miễn phí vẫn 429.
- **18/12/2026** · Rà soát lần ba (đọc lại phần khách dùng thử, đăng nhập, tài liệu, giao diện; chạy toàn bộ kiểm tra; thử thật). Lỗi tìm thấy và đã sửa, mỗi lỗi có test tái hiện (bỏ bản sửa thì test đỏ):
  - Vượt giới hạn của khách khi gửi song song: giao diện gửi nhiều tệp cùng lúc, mọi yêu cầu cùng đếm thấy số cũ (6 tệp lọt qua giới hạn 2; tạo kho cũng vậy). Nay "kiểm rồi ghi" chạy trong khóa `guests.limit_guard` (một tiến trình api nên khóa trong bộ nhớ đủ). Thử thật qua Caddy: 7 tệp cùng lúc → nhận 5, từ chối 2.
  - Nhật ký quản trị bị khách làm ngập (mỗi kho, mỗi tệp của khách một dòng): `audit` bỏ qua khách. Xóa 2 dòng cũ của khách thử.
  - Câu gợi ý của nhân viên viết cứng theo "Thời Trang Mây" (cửa hàng đã xóa) nên nhân viên điện máy bấm vào chỉ nhận "không có": bỏ danh sách viết cứng; api trả `GUEST_SAMPLE_QUESTIONS` cho khách và người thuộc cửa hàng mẫu.
  - web: khách được tạo trong lúc mở trang mà phiên mất sau đó (bị dọn, hết hạn) thì trang quay vòng "đang tải" mãi. Thử thật: xóa khách khi trang đang mở → trang tự tạo khách mới.
  - Tài liệu: README (khách, giới hạn khi deploy sau proxy khác, cách dựng lại cửa hàng để chạy bộ đo vì "Thời Trang Mây" và `eval_bot` đã bị xóa), kế hoạch MVP 8.3, kế hoạch phân quyền mục 12, PRODUCT.md.
  - Còn lại: giới hạn số câu mỗi người chưa khóa khi gửi nhiều câu song song nên có thể vượt nhẹ (có từ trước, mọi vai; chưa đo); bộ đo độ chính xác chưa chạy được tới khi dựng lại cửa hàng thời trang.
