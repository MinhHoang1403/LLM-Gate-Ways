# LLM Gateway

Trang chat giống ChatGPT, Claude, Gemini. Người dùng chọn model và mức suy luận của Gemini, rồi hỏi theo một trong hai chế độ:

- **Tài liệu:** Gemini tìm trong tài liệu lưu trên File Search của Google, trả lời kèm tên tệp làm nguồn. Không có trong tài liệu thì tìm web (nếu bật) hoặc báo "không có thông tin", không bịa.
- **Chat tự do:** trò chuyện trực tiếp với Gemini, có thể bật tìm web.

Có đăng nhập và nhiều cửa hàng (workspace): mỗi cửa hàng có kho tài liệu, nhân viên và hội thoại riêng, cửa hàng này không xem được dữ liệu của cửa hàng khác. Tài khoản tự đăng ký chỉ dùng Chat tự do. Người chưa đăng nhập tự thành **khách dùng thử**: có cửa hàng riêng để nạp tệp và hỏi, hỏi thêm được bộ tài liệu mẫu (mục 3). Chưa có HTTPS nên trang vẫn chỉ mở trên máy này (`127.0.0.1:8080`).

| Khối | Công nghệ | Vai trò |
|---|---|---|
| `web/` | React + TypeScript + Vite, Tailwind CSS, shadcn/ui, assistant-ui; Caddy | Giao diện; chuyển `/api/*` sang api |
| `api/` | FastAPI, SQLAlchemy, Alembic, google-genai | Hội thoại, tin nhắn, tài liệu; chuyển tiếp câu trả lời dạng SSE (máy chủ đẩy dữ liệu về từng đoạn) |
| `core/` | Rust (axum, tokio, reqwest) | Lõi gọi Gemini: tài liệu → web/không có, stream, token; không lưu gì |
| `db` | PostgreSQL 17 | Lưu dữ liệu (chỉ api được ghi) |

Kế hoạch chi tiết: [docs/ke-hoach-llm-gateway.md](docs/ke-hoach-llm-gateway.md). Đăng nhập và phân quyền: [docs/ke-hoach-dang-nhap-phan-quyen.md](docs/ke-hoach-dang-nhap-phan-quyen.md). Thiết kế giao diện: [web/DESIGN.md](web/DESIGN.md).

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
- `APP_DB_PASSWORD`: mật khẩu của tài khoản Postgres `llm_app` mà api dùng. Tài khoản này không vượt qua được RLS (Row-Level Security, Postgres tự lọc từng dòng theo cửa hàng), nên code có sơ suất thì dữ liệu cửa hàng khác vẫn không lộ. Sinh ngẫu nhiên: `python -c "import secrets; print(secrets.token_urlsafe(24))"`.

Kho tài liệu (File Search store của Google) **không cần cấu hình**: vào trang **Tài liệu** trên giao diện, bấm **Tạo kho**, rồi nạp tệp vào kho đó. Tạo xong là hỏi được ngay, không phải sửa `.env` hay khởi động lại.

- Chế độ Tài liệu tìm trong **tất cả** các kho đang bật cùng lúc (Gemini tự lấy đoạn liên quan ở kho nào cũng được).
- Công tắc **Dùng khi trả lời** tạm tắt một kho mà không mất tài liệu; **Xóa kho** xóa vĩnh viễn kho và tài liệu bên trong trên Google.
- Kho có trên Google mà chưa thuộc cửa hàng nào (ví dụ tạo từ bên ngoài) vào mục **Kho chưa gán** của trang Quản trị; admin chính gán cho đúng cửa hàng.
- Chưa có kho nào thì chế độ Chat tự do vẫn chạy; chế độ Tài liệu báo cần tạo kho.

Những thứ hay chỉnh khác (không cần sửa code):

| Muốn đổi | Sửa ở |
|---|---|
| Danh sách model, mức suy luận, model mặc định, bật/tắt tìm web dự phòng, từ khóa cấm, câu thông báo | `core/config.toml` |
| Hướng dẫn hệ thống (prompt) cho Tài liệu / Web / Chat | `core/prompts/*.md` |
| Số lượt hỏi–đáp gửi kèm mỗi tin nhắn | `HISTORY_TURNS` trong `.env` |
| Cho tự đăng ký, số câu mỗi 24 giờ theo vai | `ALLOW_REGISTRATION`, `DAILY_MESSAGES_USER`, `DAILY_MESSAGES_MEMBER` trong `.env` |
| Bật/tắt khách dùng thử, giới hạn của khách, câu hỏi gợi ý | `ALLOW_GUESTS`, `DAILY_MESSAGES_GUEST`, `GUEST_*` trong `.env` (mẫu và giải thích ở `.env.example`) |

Sửa `core/config.toml` hoặc prompt xong thì chạy lại `docker compose up --build -d core`. Sửa `.env` xong thì chạy `docker compose up -d core api`.

## 3. Chạy

```powershell
docker compose up --build -d
```

Mở http://localhost:8080. Lần đầu build lõi Rust mất vài phút; các lần sau dùng cache.

### Tài khoản

Lần đầu, tạo **admin chính** (chỉ có một, quản lý mọi cửa hàng và tài khoản). Lệnh hỏi mật khẩu (độ dài tối thiểu đặt bằng `PASSWORD_MIN_LENGTH` trong `.env`, mặc định 15), nên dùng một cụm từ dễ nhớ:

```powershell
docker compose exec -it api python -m app.cli tao-admin-chinh
```

Quên mật khẩu (của admin chính hay bất kỳ tài khoản nào):

```powershell
docker compose exec -it api python -m app.cli dat-lai-mat-khau admin
```

Sau đó đăng nhập ở cuối thanh bên, vào **Quản trị hệ thống**:

| Vai | Làm được |
|---|---|
| Admin chính | Tạo, đổi tên, tạm dừng, xóa cửa hàng; mọi tài khoản; cấp và thu quyền admin cửa hàng; gán kho chưa gán; chọn cửa hàng đang làm việc ở menu tài khoản |
| Admin cửa hàng | Tạo tài khoản nhân viên (mật khẩu tạm, người đó phải đổi ở lần đăng nhập đầu), đặt lại mật khẩu, khóa, đưa ra khỏi cửa hàng; xóa cả kho |
| Nhân viên | Hỏi tài liệu của cửa hàng mình; tạo kho, nạp và xóa tài liệu |
| Tài khoản thường (tự đăng ký) | Chỉ Chat tự do, 30 câu mỗi 24 giờ (nhân viên 300; mỗi lần gửi hay bấm Tạo lại tính một câu, xóa hội thoại không trả lại lượt) |

Đăng nhập sai 10 lần liền thì tài khoản bị khóa 15 phút.

### Khách dùng thử

Người chưa đăng nhập mở trang là **tự thành khách dùng thử** (không cần đăng ký), để người xem dự án thử ngay được cả hai chế độ:

- Mỗi khách có một cửa hàng riêng: tạo kho, nạp tệp, hỏi; khách khác không thấy. Khách cũng hỏi được **kho mẫu** (chỉ đọc): admin chính bấm **Dùng làm kho mẫu cho khách** ở một cửa hàng trong mục Cửa hàng của trang Quản trị, các kho đang bật của cửa hàng đó được tìm cùng kho của khách.
- Giới hạn mặc định: 20 câu mỗi khách mỗi 24 giờ, 500 câu cho mọi khách cộng lại; 2 kho, 5 tệp, 10 MB mỗi tệp; tổng tệp của mọi khách 200 MB (gói miễn phí của Google cho 1 GB lưu trữ File Search); 10 khách mới mỗi IP mỗi giờ. Đổi trong `.env` (`DAILY_MESSAGES_GUEST`, `GUEST_*`, xem `.env.example`); tắt hẳn bằng `ALLOW_GUESTS=false`.
- Khách không dùng quá 3 ngày (`GUEST_RETENTION_DAYS`) thì api tự xóa (kiểm mỗi giờ): kho trên Google, cửa hàng, hội thoại, tài khoản.
- Câu hỏi gợi ý trên màn hình trống: `GUEST_SAMPLE_QUESTIONS` (cách nhau bằng `|`), viết theo kho mẫu. Chỉ khách và người thuộc cửa hàng mẫu thấy; cửa hàng khác không có các tài liệu đó nên không hiện câu gợi ý.
- Khách không xuất hiện ở trang Quản trị, không vào được trang đó, không đổi mật khẩu, không đăng nhập lại bằng tên được. Thao tác của khách (tạo kho, nạp tệp) không ghi vào nhật ký quản trị, để nhiều khách không làm ngập nhật ký. Khách bấm Đăng nhập vào tài khoản thật thì cửa hàng thử bị bỏ lại tới lúc tự xóa.
- Giới hạn được kiểm cả khi gửi nhiều tệp cùng lúc (khóa trong bộ nhớ của api). Khóa này đúng khi api chạy **một tiến trình** như hiện tại (`api/Dockerfile`); chạy nhiều tiến trình thì phải đổi sang khóa của Postgres.
- Khi deploy: giới hạn theo IP dựa trên IP mà Caddy nhận. Đặt sau một proxy khác (Cloudflare, cân bằng tải) thì phải khai báo proxy đó tin cậy cho Caddy (`trusted_proxies`), nếu không mọi khách chung một IP và chỉ tạo được 10 khách mỗi giờ.

```powershell
docker compose logs -f api core   # xem log
docker compose down               # dừng (dữ liệu vẫn giữ trong volume db-data)
```

Nạp tài liệu: vào mục **Tài liệu** ở thanh bên, tạo kho nếu chưa có, rồi kéo thả tệp (PDF, Word .docx, Excel .xlsx, CSV, Markdown, TXT, HTML, JSON; tối đa 100 MB), có thể ghi chủ đề; có từ hai kho thì chọn kho trước khi thả tệp. Word, Excel, CSV được api đổi sang chữ trước khi nạp (Google không nhận thẳng các định dạng này), tên tệp giữ nguyên. Tệp chuyển sang "Sẵn sàng" thì chế độ Tài liệu dùng được.

Tài liệu giả lập để thử:

- `tai-lieu-shop/`: 6 tài liệu Markdown của shop thời trang "Thời Trang Mây".
- `tai-lieu-dien-may/`: 13 tài liệu (Word, PDF, Excel, CSV) của cửa hàng điện máy "Điện Máy Ánh Sao", chia 3 thư mục ứng với 3 kho (sản phẩm điện tử, gia dụng, chính sách). `CAU-HOI-THU.md` có 38 câu hỏi kèm đáp án và file nguồn. Sinh lại bằng `uv run tao_tai_lieu.py` trong thư mục đó.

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

Câu hỏi soạn theo tài liệu thời trang trong `tai-lieu-shop/`, nên cần một cửa hàng có đủ 6 tệp đó và một tài khoản nhân viên của cửa hàng ấy. Hệ thống hiện **chưa có** cửa hàng này (cửa hàng "Thời Trang Mây" và tài khoản `eval_bot` đã bị xóa ngày 17/12/2026). Muốn đo lại:

1. Trang Quản trị → Cửa hàng: tạo một cửa hàng (ví dụ "Thời Trang Mây").
2. Tạo một tài khoản nhân viên thuộc cửa hàng đó; đăng nhập một lần để đổi mật khẩu tạm.
3. Đăng nhập tài khoản đó, vào Tài liệu, tạo kho và nạp 6 tệp `.md` trong `tai-lieu-shop/`.
4. Điền `EVAL_USERNAME`, `EVAL_PASSWORD` trong `.env`.

Bộ tài liệu điện máy (`tai-lieu-dien-may/`) chưa có bộ chấm tự động; câu hỏi kèm đáp án để thử tay ở `tai-lieu-dien-may/CAU-HOI-THU.md`.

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
| Tài khoản (mật khẩu băm Argon2id), phiên đăng nhập, cửa hàng, nhật ký quản trị; hội thoại, tin nhắn, nguồn, số token, câu báo lỗi; danh sách kho và tài liệu | PostgreSQL, volume Docker `db-data` (còn sau khi tắt hay build lại; `docker compose down -v` sẽ xóa) |
| Nội dung tài liệu (đã chia đoạn, lập chỉ mục) | File Search store trên máy chủ Google, đến khi xóa |
| Lựa chọn trên giao diện (model, mức suy luận, chế độ, Tìm web, thanh bên) | localStorage của trình duyệt |
| API key, mật khẩu Postgres, tài khoản đo độ chính xác | `.env` (không commit) |
| Cửa hàng, kho, tài liệu, hội thoại của khách dùng thử | Như trên, tự xóa sau `GUEST_RETENTION_DAYS` ngày không dùng (kho trên Google xóa trước) |

## 8. Bản dự phòng Docker

Mỗi lần build xong và đã kiểm tra, bản đang chạy trước đó được gắn nhãn `fallback` (`llmgateways-core:fallback`, `llmgateways-api:fallback`, `llmgateways-web:fallback`); image cũ hơn được xóa. Bản mới lỗi thì quay về bản dự phòng:

```powershell
foreach ($s in 'core','api','web') { docker tag "llmgateways-${s}:fallback" "llmgateways-${s}:latest" }
docker compose up -d --no-build
```

Bản dự phòng có thể cần migration cũ hơn: nếu api báo lỗi cơ sở dữ liệu thì build lại bản mới thay vì quay về.

