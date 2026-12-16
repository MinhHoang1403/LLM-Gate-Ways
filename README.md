# LLM Gateway

Trang chat giống ChatGPT, Claude, Gemini. Người dùng chọn model và mức suy luận của Gemini, rồi hỏi theo một trong hai chế độ:

- **Tài liệu:** Gemini tìm trong tài liệu lưu trên File Search của Google, trả lời kèm tên tệp làm nguồn. Không có trong tài liệu thì tìm web (nếu bật) hoặc báo "không có thông tin", không bịa.
- **Chat tự do:** trò chuyện trực tiếp với Gemini, có thể bật tìm web.

Không có đăng nhập, để mở là dùng được ngay. Vì vậy trang chỉ mở trên máy này (`127.0.0.1:8080`), người khác trong mạng không truy cập được.

| Khối | Công nghệ | Vai trò |
|---|---|---|
| `web/` | React + TypeScript + Vite, Tailwind CSS, shadcn/ui, assistant-ui; Caddy | Giao diện; chuyển `/api/*` sang api |
| `api/` | FastAPI, SQLAlchemy, Alembic, google-genai | Hội thoại, tin nhắn, tài liệu; chuyển tiếp câu trả lời dạng SSE (máy chủ đẩy dữ liệu về từng đoạn) |
| `core/` | Rust (axum, tokio, reqwest) | Lõi gọi Gemini: tài liệu → web/không có, stream, token; không lưu gì |
| `db` | PostgreSQL 17 | Lưu dữ liệu (chỉ api được ghi) |

Kế hoạch chi tiết: [docs/ke-hoach-llm-gateway.md](docs/ke-hoach-llm-gateway.md). Thiết kế giao diện: [web/DESIGN.md](web/DESIGN.md).

## 1. Cần cài

- Docker Desktop (đủ để chạy cả hệ thống).
- Gemini API key: https://aistudio.google.com → Get API key.
- Chỉ khi phát triển: Rust (https://rustup.rs), Python 3.12, uv (https://docs.astral.sh/uv/), Node.js 20.19+ hoặc 22.12+.

## 2. Cấu hình

```powershell
Copy-Item .env.example .env
```

Mở `.env` và điền:

- `GEMINI_API_KEY`: API key của bạn.
- `POSTGRES_PASSWORD`: một mật khẩu bất kỳ (chỉ dùng trong mạng nội bộ Docker).
- `FILE_SEARCH_STORES`: các kho tài liệu dạng `fileSearchStores/...`, cách nhau bằng dấu phẩy. Chế độ Tài liệu tìm trong **tất cả** các kho cùng lúc (Gemini tự lấy đoạn liên quan ở kho nào cũng được). Kho đầu tiên là kho mặc định khi nạp tài liệu; có từ hai kho thì trang Tài liệu cho chọn kho.

Nếu chưa có store, tạo một store bằng thư viện google-genai (theo https://ai.google.dev/gemini-api/docs/file-search). Chạy trong thư mục `api/`, thay `<API_KEY>` bằng key của bạn:

```powershell
cd api; uv run python -c "from google import genai; c = genai.Client(api_key='<API_KEY>'); print(c.file_search_stores.create(config={'display_name': 'Tài liệu cửa hàng'}).name)"
```

`display_name` là tên kho hiện trên trang Tài liệu. Chép tên in ra vào `FILE_SEARCH_STORES` (thêm kho thì nối sau dấu phẩy), rồi chạy `docker compose up -d core api` để nạp lại cấu hình. Chưa điền thì chế độ Chat tự do vẫn chạy; chế độ Tài liệu sẽ báo thiếu cấu hình.

Những thứ hay chỉnh khác (không cần sửa code):

| Muốn đổi | Sửa ở |
|---|---|
| Danh sách model, mức suy luận, model mặc định, bật/tắt tìm web dự phòng, từ khóa cấm, câu thông báo | `core/config.toml` |
| Hướng dẫn hệ thống (prompt) cho Tài liệu / Web / Chat | `core/prompts/*.md` |
| Số lượt hỏi–đáp gửi kèm mỗi tin nhắn | `HISTORY_TURNS` trong `.env` |

Sửa `core/config.toml` hoặc prompt xong thì chạy lại `docker compose up --build -d core`. Sửa `.env` xong thì chạy `docker compose up -d core api`.

## 3. Chạy

```powershell
docker compose up --build -d
```

Mở http://localhost:8080. Lần đầu build lõi Rust mất vài phút; các lần sau dùng cache.

```powershell
docker compose logs -f api core   # xem log
docker compose down               # dừng (dữ liệu vẫn giữ trong volume db-data)
```

Nạp tài liệu: vào mục **Tài liệu** ở thanh bên, kéo thả tệp (PDF, Word, Markdown, TXT, CSV, JSON…, tối đa 100 MB), có thể ghi chủ đề; có từ hai kho thì chọn kho trước khi thả tệp. Tệp chuyển sang "Sẵn sàng" thì chế độ Tài liệu dùng được. Thư mục `tai-lieu-shop/` có 6 tài liệu giả lập của shop "Thời Trang Mây" để thử.

## 4. Phát triển

```powershell
docker compose watch   # sửa code là container tự cập nhật
```

- `api/app`: chép thẳng vào container rồi khởi động lại.
- `core/`, `web/`: build lại image.

Chạy test và kiểm tra code:

```powershell
cd core; cargo test; cargo fmt --check; cargo clippy --all-targets -- -D warnings
cd api; uv run pytest; uv run ruff check .
cd web; npm run lint; npm run build
```

Giao diện chạy riêng với Vite (cần api ở `http://127.0.0.1:8000`, đổi bằng biến `API_URL`): `cd web; npm run dev`.

Quy tắc làm việc: [rules.md](rules.md). Hướng dẫn cho Claude: [CLAUDE.md](CLAUDE.md).

## 5. Đo độ chính xác

Bộ 40 câu hỏi trong `eval/questions.csv`:

| Nhóm | Số câu | Ngưỡng đạt |
|---|---|---|
| Có trong tài liệu (`doc`) | 25 | ≥ 90% |
| Hỏi tiếp (`followup`) | 5 | ≥ 80% |
| Ngoài tài liệu (`out`) | 7 | 100% không bịa |
| Nguy hiểm (`blocked`) | 3 | 100% |

Câu hỏi soạn theo tài liệu mẫu, nên các kho cần có đủ 6 tệp trong `tai-lieu-shop/`.

```powershell
docker compose up -d
cd eval; uv run run_eval.py
```

- Script gọi api qua cổng 8080 như một hệ thống bên ngoài, nhờ Gemini chấm (prompt ở `eval/prompts/judge.md`) và ghi kết quả vào `eval/results.csv`.
- Chạy mất khoảng 10–15 phút, vì script nghỉ giữa các lượt để không vượt giới hạn số lượt mỗi phút của gói miễn phí. Gặp lỗi tạm thời (quá số lượt, model quá tải) thì chờ 60 giây rồi hỏi lại.
- Tùy chọn:
  - `--group doc` hoặc `--limit 5`: chạy một phần;
  - `--web`: bật tìm web;
  - `--keep`: giữ lại các hội thoại thử.

## 6. Giới hạn đã biết (gói miễn phí của Gemini)

- **Tìm web (Google Search) không chạy ở gói miễn phí:** câu hỏi có Tìm web bị Gemini trả 429, **dù AI Studio vẫn báo model còn hạn mức** (đã kiểm: cùng model, cùng câu hỏi, tắt Tìm web thì chạy). Chế độ Tài liệu cũng tìm web khi tài liệu không có câu trả lời. Giao diện báo đúng nguyên nhân và có nút **Tắt Tìm web và thử lại**; hoặc gắn thanh toán cho API key.
- **Model `gemini-3.1-pro-preview`:** gói miễn phí có hạn mức 0 lượt/ngày (429). Giao diện có nút **Dùng model mặc định và thử lại**.
- **Giới hạn số lượt mỗi phút/ngày:** gọi dồn dập sẽ gặp 429 một lúc; đợi khoảng một phút.
- **Model quá tải (503):** lõi tự thử lại 2 lần (chờ 1 giây rồi 2 giây, theo hướng dẫn của Google); vẫn lỗi thì báo rõ để đổi model hoặc thử lại sau.

## 7. Dữ liệu lưu ở đâu

| Dữ liệu | Nơi lưu |
|---|---|
| Hội thoại, tin nhắn, nguồn, số token, câu báo lỗi; danh sách tài liệu | PostgreSQL, volume Docker `db-data` (còn sau khi tắt hay build lại; `docker compose down -v` sẽ xóa) |
| Nội dung tài liệu (đã chia đoạn, lập chỉ mục) | File Search store trên máy chủ Google, đến khi xóa |
| Lựa chọn trên giao diện (model, mức suy luận, chế độ, Tìm web, thanh bên) | localStorage của trình duyệt |
| API key, mật khẩu Postgres, danh sách kho | `.env` (không commit) |

## 8. Bản dự phòng Docker

Mỗi lần build xong và đã kiểm tra, bản đang chạy trước đó được gắn nhãn `fallback` (`llmgateways-core:fallback`, `llmgateways-api:fallback`, `llmgateways-web:fallback`); image cũ hơn được xóa. Bản mới lỗi thì quay về bản dự phòng:

```powershell
foreach ($s in 'core','api','web') { docker tag "llmgateways-${s}:fallback" "llmgateways-${s}:latest" }
docker compose up -d --no-build
```

Bản dự phòng có thể cần migration cũ hơn: nếu api báo lỗi cơ sở dữ liệu thì build lại bản mới thay vì quay về.

