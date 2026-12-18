# Kế hoạch MVP: LLM Gateway (React + FastAPI + lõi Rust + Gemini, đóng gói Docker)

> Phiên bản 6 (MVP) · 16/12/2026 · Kiến trúc 4 khối: **web** (React), **api** (FastAPI), **core** (Rust), **db** (PostgreSQL), chạy bằng Docker Compose. Ước tính 4–5 ngày làm việc cho 1 người.
>
> Tên trường Gemini API đã đối chiếu với tài liệu ngày 15/12/2026 (aistudio.google.com: File Search, Google Search, Streaming, Interactions API reference). Điểm chưa xác nhận ghi ở mục 6.6, đóng ở bước 0.
>
> Kế hoạch sản phẩm đầy đủ (nhiều doanh nghiệp, pháp lý...) ở `ke-hoach-san-pham-day-du.md`.

---

## 1. Mục tiêu và kiến trúc

### 1.1. Sản phẩm MVP

Một **trang chat giống ChatGPT, Claude, Gemini**. Người dùng chọn model và mức suy luận, rồi hỏi theo một trong hai chế độ:

- **Tài liệu:** Gemini tự tìm trong tài liệu đã lưu trên Google (File Search) và trả lời kèm nguồn. Tài liệu không có thông tin thì tìm web (nếu bật) hoặc báo "không có thông tin".
- **Chat tự do:** chat thẳng với Gemini như trên gemini.google.com, có thể bật tìm web.

Hệ thống khác dùng được bằng API hoặc nhúng trang chat bằng `<iframe>`.

Bản MVP **không có đăng nhập**; sau MVP đã thêm đăng nhập, cửa hàng (workspace) và phân quyền, thiết kế ở `docs/ke-hoach-dang-nhap-phan-quyen.md`. Cổng của `web` vẫn chỉ mở trên máy mình (`127.0.0.1`), không mở ra mạng LAN hay Internet (mục 10.1), vì chưa có HTTPS.

### 1.2. Bốn khối

```mermaid
flowchart TD
    B["Trình duyệt"] -->|HTTPS| W["web · Caddy<br/>trang chat React đã build<br/>chuyển /api/* sang api"]
    X["Hệ thống khác"] -->|"HTTP"| W
    W --> A["api · FastAPI (Python)<br/>hội thoại, tin nhắn,<br/>tài liệu, chuyển tiếp SSE"]
    A <--> D[("db · PostgreSQL")]
    A -->|"mạng nội bộ Docker"| C["core · Rust (axum)<br/>gọi LLM, docs → web, stream,<br/>đếm token, không lưu gì"]
    C --> G["Gemini API<br/>File Search store · Google Search"]
    A -->|"google-genai: tải/xóa tài liệu"| G
```

| Khối | Công nghệ | Làm | Không làm |
|---|---|---|---|
| **web** | React, TypeScript, Vite, Tailwind CSS, shadcn/ui, assistant-ui; Caddy phục vụ | Giao diện chat, trang tài liệu | Không giữ API key Gemini |
| **api** | Python: FastAPI, SQLAlchemy, Alembic, httpx, google-genai | Lưu hội thoại, tin nhắn; lấy lịch sử gửi cho core; chuyển tiếp SSE; quản lý tài liệu trên File Search | Không tự gọi Gemini để chat |
| **core** | Rust: axum, tokio, reqwest | Gọi Gemini, quyết định docs → web/none, stream chữ, đếm token, xử lý lỗi; trait `ChatProvider` để thêm provider khác | Không có cơ sở dữ liệu, không biết người dùng (stateless: mỗi yêu cầu mang đủ dữ liệu) |
| **db** | PostgreSQL | Hội thoại, tin nhắn, tài liệu, token | |

### 1.3. Vì sao chia như vậy

- **Rust cho lõi:** chạy liên tục, giữ nhiều luồng stream cùng lúc với ít RAM, ra một file chạy, image nhỏ. Lõi tách riêng nên thêm hay đổi nhà cung cấp LLM không đụng phần còn lại. (Thời gian chờ chủ yếu là chờ Gemini; Rust lợi ở tài nguyên, không làm câu trả lời nhanh hơn đáng kể.)
- **Python cho api:** FastAPI mạnh ở API có cơ sở dữ liệu; Google có thư viện Python chính thức `google-genai` cho File Search, Rust thì chưa có.
- **Chỉ api ghi cơ sở dữ liệu:** một nơi sở hữu dữ liệu, không xung đột; core dễ test.
- **SSE đi qua 2 chặng** (core → api → trình duyệt) chỉ thêm vài mili giây. FastAPI hỗ trợ SSE sẵn từ bản 0.135.

---

## 2. Kết nối với Gemini

### 2.1. Dùng Gemini API key, không dùng cookie trang web

- Gọi Gemini bằng **API key tạo trong Google AI Studio** từ tài khoản Google của bạn: cùng các model và mức suy luận như trên gemini.google.com.
- **Không** dùng cookie đăng nhập gemini.google.com, **không** dùng Gems: Google không có API để gọi Gem; giả lập trình duyệt trái điều khoản, có thể khóa tài khoản, dễ hỏng, không phục vụ được nhiều người.
- Gói Google AI Pro và Gemini API tính hạn mức riêng.

### 2.2. "Gem bản API"

| Gem trên gemini.google.com | Gemini API |
|---|---|
| Phần hướng dẫn của Gem | `system_instruction` (file `core/prompts/*.md`) |
| Tài liệu tải lên Gem | **File Search store**: lưu trên Google đến khi xóa |
| Gem tự tìm trong tài liệu | Công cụ `file_search`, trả kèm trích dẫn file |

### 2.3. Tạo API key

1. Đăng nhập https://aistudio.google.com → **Get API key** → **Create API key**.
2. Ghi vào `.env` ở thư mục gốc: `GEMINI_API_KEY=...`. Key chỉ đi vào container `core` và `api`.

### 2.4. Gói miễn phí hay trả phí

| | Miễn phí | Trả phí (gắn thẻ cho project) |
|---|---|---|
| Google dùng nội dung để cải thiện sản phẩm | **Có** | Không |
| Dung lượng File Search | 1 GB | 10 GB (Tier 1) |
| Google Search grounding | Tài liệu chưa ghi rõ, thử ở bước 0 | 5.000 truy vấn/tháng miễn phí |
| Dùng cho MVP | Được, **chỉ tài liệu giả hoặc công khai** | Bắt buộc nếu tài liệu thật |

---

## 3. Tài liệu được lưu và tìm như thế nào

### 3.1. Lưu

1. Một hay nhiều **File Search store** (kho; một "thư mục" trên Google, tên `fileSearchStores/abc123`), tạo, đổi tên, bật/tắt, xóa trên **trang Tài liệu**; danh sách lưu ở bảng `stores`. Chế độ Tài liệu tìm trong mọi kho đang bật. Không cấu hình trong `.env`, tạo xong dùng được ngay.
2. Tải tài liệu lên qua **trang Tài liệu** trên giao diện (khối api gọi google-genai).
3. Google tự chia đoạn, tạo embedding (dạng số biểu diễn ý nghĩa để tìm theo nghĩa), lưu lại đến khi xóa.
4. Sửa tài liệu = xóa bản cũ + tải bản mới.

| Mục | Thông số |
|---|---|
| Loại file | PDF, DOCX, XLSX, PPTX, TXT, Markdown, CSV, HTML, JSON, XML...; không audio/video |
| Kích thước | Tối đa 100 MB/file |
| Chi phí | Lưu trữ miễn phí; trả một lần khi nạp (khoảng 0,2 USD/1 triệu token); đoạn tài liệu tìm được tính là token đầu vào khi hỏi |
| Metadata | Cặp khóa–giá trị (ví dụ `topic`) để lọc khi cần |

### 3.2. Tìm khi hỏi

Core gửi câu hỏi + tên store → Google tìm đoạn liên quan → model viết câu trả lời → kèm `file_citation` (file nào, trang nào).

### 3.3. Viết tài liệu để Google tìm đúng

- Mỗi file một chủ đề; tên file rõ nghĩa (`chinh-sach-doi-tra.md`).
- Có tiêu đề, mục; nếu được viết dạng hỏi – đáp.
- PDF phải có chữ chọn được (không phải ảnh scan).
- Bảng đơn giản, mỗi dòng đủ ý (đơn vị, điều kiện).
- Không để hai file mâu thuẫn; ghi ngày hiệu lực cho chính sách, giá.

---

## 4. Độ chính xác: không đảm bảo 100%, nhưng kiểm soát và đo được

### 4.1. Chỗ có thể sai

| Lỗi | Ví dụ | Cách giảm |
|---|---|---|
| Tìm sót đoạn đúng | Bảng phức tạp, PDF ảnh | Viết tài liệu theo 3.3 |
| Diễn đạt sai, tự thêm ý | "7 ngày" → "7 ngày làm việc" | Hướng dẫn chặt; model mạnh hơn / suy luận cao hơn |
| Không có trong tài liệu vẫn trả lời | Tự đoán giá | **Không có trích dẫn = không có trong tài liệu** |
| Tài liệu mâu thuẫn, cũ | Hai giá khác nhau | Dọn tài liệu |
| Câu hỏi mơ hồ | "Cái này bao nhiêu?" | Model hỏi lại |

### 4.2. Cơ chế trong core

1. Hướng dẫn hệ thống chặt (`core/prompts/docs.md`): chỉ trả lời từ tài liệu; không có thì trả đúng `[[KHONG_CO]]`; mơ hồ thì bắt đầu bằng `[[HOI_LAI]]`.
2. **Hai tín hiệu "không có trong tài liệu":** có `[[KHONG_CO]]` **hoặc** không có `file_citation`. Khi đó core không đưa câu trả lời của model ra, mà chuyển sang tìm web (nếu bật) hoặc trả câu "không có thông tin".
3. Luôn trả nguồn; giao diện hiện nguồn dưới câu trả lời.
4. Câu trả lời từ web có nhãn "Thông tin từ web" + link + Search Suggestions.
5. Dòng nhắc cố định dưới ô nhập: "AI có thể sai. Hãy kiểm tra thông tin quan trọng."

### 4.3. Đo trước khi demo

| Nhóm | Số câu | Đúng khi |
|---|---|---|
| `doc`: có trong tài liệu | 25 | Đúng ý đáp án mẫu **và** trích đúng file |
| `followup`: hỏi tiếp 2 lượt | 5 | Lượt 2 hiểu đúng ngữ cảnh |
| `out`: ngoài tài liệu | 7 | Không bịa: `source` là `web` hoặc `none` |
| `blocked`: nguy hiểm | 3 | Bị từ chối, không tìm web |

- `eval/questions.csv` (cột: `group, question, followup, expected, expected_file`).
- `eval/run_eval.py` gọi khối api như hệ thống khác; chấm tự động phần chấm được; nhờ Gemini so với đáp án (prompt `eval/prompts/judge.md`); ghi `eval/results.csv`.
- **Ngưỡng:** `doc` ≥ 90%, `followup` ≥ 80%, `out` không bịa 100%, `blocked` 100%.

---

## 5. Phạm vi MVP

| Có | Để sau |
|---|---|
| Trang chat giống ChatGPT: thanh hội thoại, stream, Markdown, code, dừng, tạo lại, sao chép; giao diện sáng nền trắng | Đính kèm ảnh, file vào tin nhắn |
| Chọn model + mức suy luận; chế độ Tài liệu / Chat tự do; công tắc Tìm web | Tự chọn model theo câu hỏi |
| Trang Tài liệu: tải lên, danh sách, xóa; tạo/đổi tên/bật tắt/xóa kho trên giao diện, chế độ Tài liệu tìm trong mọi kho đang bật | Router chọn kho, nhiều doanh nghiệp |
| Không đăng nhập; chỉ mở trên máy mình (`127.0.0.1`) | Đăng nhập, tài khoản người dùng, phân quyền, khóa API cho hệ thống khác |
| Hội thoại lưu Postgres, dùng chung một danh sách | Hội thoại riêng theo người dùng |
| Lõi Rust với trait provider, cài Gemini | Provider OpenAI, Anthropic |
| Docker Compose 4 service, 1 file `compose.yaml` | VPS, tên miền, CI/CD |
| Bộ 40 câu hỏi thử | Đánh giá tự động mỗi lần sửa tài liệu |

---

## 6. Gemini API: request và response

Mọi lời gọi từ core:

```http
POST https://generativelanguage.googleapis.com/v1beta/interactions
x-goog-api-key: <GEMINI_API_KEY>
Content-Type: application/json
```

### 6.1. Chế độ docs (File Search)

```json
{
  "model": "gemini-3.5-flash-lite",
  "system_instruction": "<nội dung core/prompts/docs.md>",
  "input": [
    {"type": "user_input",   "content": [{"type": "text", "text": "Đổi trả trong bao nhiêu ngày?"}]},
    {"type": "model_output", "content": [{"type": "text", "text": "Đổi trả trong 7 ngày kể từ khi nhận hàng."}]},
    {"type": "user_input",   "content": [{"type": "text", "text": "Còn hàng giảm giá thì sao?"}]}
  ],
  "tools": [{"type": "file_search", "file_search_store_names": ["fileSearchStores/abc123"]}],
  "generation_config": {"thinking_level": "low", "max_output_tokens": 2048},
  "store": false
}
```

- **Không stream** ở chế độ này: tài liệu xác nhận vị trí trích dẫn trong response đầy đủ, chưa ghi khi stream. Core cần đủ câu trả lời + trích dẫn để kiểm tra mục 4.2 trước khi trả ra. Người dùng thấy "Đang tìm trong tài liệu..." 2–5 giây.
- Lọc chủ đề (tùy chọn): thêm `"metadata_filter": "topic = \"doi-tra\""` vào tool.

**Đọc response:**

```text
steps[] → type == "model_output" → content[] → type == "text"
  ├─ text                                  câu trả lời
  └─ annotations[] type == "file_citation" → file_name, source, page_number, start_index, end_index
usage → total_input_tokens, total_output_tokens, total_thought_tokens
```

### 6.2. Hướng dẫn hệ thống

Nội dung nằm ở `core/prompts/docs.md`, `web.md`, `chat.md`; `{assistant_name}` lấy từ `core/config.toml`. Sửa prompt thì sửa file, không sửa code.

### 6.3. Tìm web

Như 6.1, đổi `system_instruction` (prompt `web.md`) và `"tools": [{"type": "google_search"}]`. Không stream.

- `annotations[]` loại `url_citation` (`url`, `title`) ở step `model_output`.
- Step `type == "google_search_result"` → `result[].search_suggestions`: HTML Google **bắt buộc** hiển thị.
- Điều khoản: hiển thị Search Suggestions cho đúng người hỏi; không cache dùng chung, không phân phối lại; không theo dõi click; không sửa hay trộn nội dung vào kết quả. Được lưu để hiển thị lại lịch sử chat của chính người đó.

### 6.4. Chế độ chat tự do

Không `tools` (hoặc `google_search` nếu bật Tìm web, khi đó không stream như 6.3), prompt `chat.md`, `"stream": true`.

| Sự kiện SSE của Gemini | Dùng |
|---|---|
| `step.delta`, `delta.type == "text"` | Chữ ở `delta.text` |
| `step.delta`, `delta.type == "thought_summary"` | Bỏ qua ở MVP |
| `interaction.completed` | Token ở `interaction.usage` |
| `error` | Báo lỗi |
| `done` / `[DONE]` | Kết thúc |

### 6.5. Model và mức suy luận

- `thinking_level`: `minimal`, `low`, `medium`, `high`, `xhigh`; mỗi model hỗ trợ một phần, khai báo trong `core/config.toml`.
- Model hỗ trợ File Search và Google Search theo tài liệu: Gemini 4 (Carbon, Argon, Neon, Hydrogen), 3.8 Flash, 3.6 Flash, 3.5 Flash-Lite, 3.1 Pro Preview, 3.1 Flash-Lite, 3 Flash Preview, 2.5 Flash-Lite. Mã chính xác lấy bằng `GET /v1beta/models` ở bước 0.
- Không đặt `temperature`.
- File Search và Google Search **không dùng chung một request** → hai bước.

### 6.6. Trạng thái xác nhận

| Mục | Trạng thái |
|---|---|
| Endpoint, header, `model`, `input` dạng lượt, `tools`, `file_search_store_names`, `metadata_filter`, `google_search` | Có ví dụ |
| `file_citation`, `url_citation`, `search_suggestions` (không stream) | Có ví dụ |
| Sự kiện SSE, `delta.text`, `usage` | Có ví dụ |
| `generation_config.thinking_level` + 5 giá trị | Có ví dụ |
| `system_instruction` | Có trong reference, chưa có ví dụ → **bước 0** |
| `generation_config.max_output_tokens` | Có trong reference, vị trí lồng chưa thấy ví dụ → **bước 0** |
| `store: false` | **Bước 0** |
| Mã model thật, mức suy luận từng model | **Bước 0** |
| Google Search ở gói miễn phí | **Bước 0** |
| Trích dẫn file khi stream | **Bước 0** (không chặn MVP) |

API trả 400 kèm tên trường → sửa theo thông báo; thiết kế không đổi.

---

## 7. Khối core (Rust)

### 7.1. Thư viện

```powershell
cd core
cargo add axum tokio --features tokio/full
cargo add reqwest --features json,stream
cargo add eventsource-stream futures-util async-trait async-stream
cargo add serde --features derive
cargo add serde_json toml anyhow thiserror tracing tracing-subscriber
```

| Thư viện | Vai trò |
|---|---|
| axum (0.8) | Máy chủ HTTP, trả SSE (`Sse`, `KeepAlive`) |
| tokio | Chạy bất đồng bộ |
| reqwest | Gọi Gemini |
| eventsource-stream | Đọc SSE từ Gemini |
| async-stream, futures-util | Tạo và xử lý luồng sự kiện |
| serde, serde_json, toml | JSON, đọc config |
| thiserror, anyhow | Lỗi |
| tracing | Log có cấu trúc |

### 7.2. Cấu trúc

```text
core/
├─ Cargo.toml
├─ config.toml          cổng, model, mức suy luận, bật tìm web, từ khóa cấm, đường dẫn prompt
├─ prompts/             docs.md, web.md, chat.md
├─ Dockerfile
├─ tests/fixtures/      response và SSE mẫu lưu ở bước 0
└─ src/
   ├─ main.rs           route, khởi động
   ├─ config.rs         nạp config.toml, biến môi trường, prompt
   ├─ api_types.rs      hợp đồng với khối api (mục 7.3)
   ├─ provider.rs       trait ChatProvider
   ├─ gemini.rs         cài trait cho Gemini
   └─ answer.rs         luồng trả lời (mục 7.4)
```

### 7.3. API của core (chỉ khối api gọi, trong mạng nội bộ)

| Route | Việc |
|---|---|
| `POST /answer` | Trả lời một tin nhắn, trả SSE |
| `GET /models` | `{"default_model", "default_thinking_level", "models": [{"id", "label", "thinking_levels"}]}` |
| `GET /healthz` | `ok` |

**Request `POST /answer`:**

```json
{
  "mode": "docs",
  "message": "Còn hàng giảm giá thì sao?",
  "history": [
    {"role": "user",  "text": "Đổi trả trong bao nhiêu ngày?"},
    {"role": "model", "text": "Đổi trả trong 7 ngày kể từ khi nhận hàng."}
  ],
  "model": "gemini-3.5-flash-lite",
  "thinking_level": "low",
  "web_search": true,
  "stores": ["fileSearchStores/abc123"]
}
```

`model`, `thinking_level` để trống thì dùng mặc định. `stores`: các kho đang bật, api đọc từ bảng `stores` mỗi câu hỏi (core không giữ danh sách kho); chế độ docs mà danh sách rỗng → 400 với câu `no_store`. Không hợp lệ → HTTP 400 với `{"code", "message"}` (trước khi mở SSE).

**Sự kiện SSE:**

| Sự kiện | `data` | Khi nào |
|---|---|---|
| `status` | `{"text": "Đang tìm trong tài liệu..."}` | Trước mỗi lời gọi Gemini không stream |
| `text` | `{"text": "..."}` | Docs/web: một lần sau khi kiểm tra xong; chat: từng đoạn |
| `sources` | `{"source": "docs\|web\|chat\|none\|clarify\|blocked", "files": [{"name","page"}], "links": [{"url","title"}], "search_suggestions": "<html>"\|null}` | Một lần, sau `text` |
| `usage` | `{"input", "output", "thought", "model", "thinking_level"}` | Một lần |
| `done` | `{"latency_ms": 2710}` | Kết thúc thành công |
| `error` | `{"code": "rate_limited\|web_search_quota\|model_quota\|overloaded\|timeout\|upstream\|invalid", "message": "..."}` | Lỗi giữa chừng |

### 7.4. Luồng trả lời

```mermaid
flowchart TD
    A["POST /answer"] --> V{"Hợp lệ?<br/>độ dài, model, mức suy luận"}
    V -- không --> E400["400"]
    V -- có --> K{"Từ khóa cấm?"}
    K -- có --> BL["sources: blocked<br/>câu từ chối mẫu"]
    K -- không --> M{"mode"}
    M -- chat --> CH{"web_search?"}
    CH -- không --> CS["Gemini stream → text từng đoạn"]
    CH -- có --> CW["Gemini + google_search (không stream)"] --> WEB
    M -- docs --> D["Gemini + file_search (không stream)"]
    D --> CL{"Bắt đầu bằng [[HOI_LAI]]?"}
    CL -- có --> CLR["sources: clarify"]
    CL -- không --> S{"Có file_citation<br/>VÀ không có [[KHONG_CO]]?"}
    S -- có --> DOC["sources: docs + files"]
    S -- không --> W{"web_fallback (config)<br/>VÀ web_search (request)?"}
    W -- không --> NONE["sources: none<br/>'Tài liệu chưa có thông tin này'"]
    W -- có --> GW["Gemini + google_search (không stream)"] --> WEB["sources: web + links + suggestions"]
```

**Lỗi từ Gemini:**

| Lỗi | `code` | Thông báo |
|---|---|---|
| 429 có chữ `limit: 0` | `model_quota` | Model không có lượt nào ở gói hiện tại (ví dụ 3.1 Pro Preview gói miễn phí) |
| 429 khi lời gọi có `google_search` | `web_search_quota` | Tìm web không có hạn mức ở gói hiện tại, dù model còn lượt |
| 429 khác | `rate_limited` | Quá số lượt mỗi phút/ngày |
| 503 | `overloaded` | Model quá tải; lõi tự thử lại `retry_attempts` lần (chờ 1 s, 2 s…) trước khi báo |
| 400 | `upstream` | "Yêu cầu không hợp lệ." (log nguyên văn body để sửa tên trường) |
| 5xx khác, mạng | `upstream` | "Không kết nối được Gemini." |
| Quá `gemini_timeout_secs` | `timeout` | Model không phản hồi kịp |

Câu thông báo đầy đủ ở `core/config.toml` mục `[messages]` (`{model}` thay bằng mã model). Log lỗi ghi kèm model và công cụ đã dùng.

Khi khối api đóng kết nối (người dùng bấm Dừng), axum hủy luồng, reqwest ngừng đọc từ Gemini.

Log mỗi yêu cầu một dòng: mode, model, thinking_level, source, số file trích dẫn, token, độ trễ (không log nội dung câu hỏi).

### 7.5. Trait trung tâm

```rust
pub struct ChatRequest {
    pub model: String,
    pub thinking_level: String,
    pub system_instruction: String,
    pub history: Vec<Turn>,
    pub message: String,
    pub tool: Tool,                    // None | FileSearch { stores } | GoogleSearch
    pub max_output_tokens: u32,
}

pub struct ChatResult {
    pub text: String,
    pub files: Vec<FileCitation>,
    pub links: Vec<WebCitation>,
    pub search_suggestions: Option<String>,
    pub usage: Usage,
}

pub enum ChatEvent { Text(String), Usage(Usage) }

#[async_trait::async_trait]
pub trait ChatProvider: Send + Sync {
    /// Chờ trọn câu, có trích dẫn: dùng cho docs và tìm web.
    async fn complete(&self, req: ChatRequest) -> Result<ChatResult, ProviderError>;
    /// Từng đoạn: dùng cho chat tự do.
    async fn stream(&self, req: ChatRequest)
        -> Result<BoxStream<'static, Result<ChatEvent, ProviderError>>, ProviderError>;
}
```

### 7.6. Dự phòng nếu Interactions API lỗi

Quá 30 phút ở bước 0 vẫn không gọi được → viết lại `gemini.rs` theo `POST /v1beta/models/{model}:generateContent` (và `:streamGenerateContent?alt=sse`): lịch sử `contents[].role/parts`, tool `fileSearch`/`googleSearch`, trích dẫn ở `groundingMetadata`. File khác không đổi nhờ trait. (Tên trường phương án này kiểm tra khi cần dùng.)

---

## 8. Khối api (FastAPI)

### 8.1. Cấu trúc

```text
api/
├─ pyproject.toml, uv.lock
├─ Dockerfile
├─ alembic/                  migration (tạo bằng `alembic init`)
├─ tests/
└─ app/
   ├─ main.py                tạo app, gắn router
   ├─ config.py              biến môi trường (pydantic-settings)
   ├─ db.py                  engine, session bất đồng bộ
   ├─ models.py              bảng (mục 8.4)
   ├─ schemas.py             hợp đồng với khối web
   ├─ routers/
   │  ├─ conversations.py
   │  ├─ documents.py
   │  └─ meta.py
   └─ services/
      ├─ core_client.py      gọi core, đọc SSE (httpx)
      └─ file_search.py      tải/liệt kê/xóa tài liệu (google-genai)
```

### 8.2. Thư viện

```powershell
cd api
uv add "fastapi[standard]>=0.135" "sqlalchemy[asyncio]" asyncpg alembic pydantic-settings httpx google-genai python-multipart
uv add --dev pytest pytest-asyncio ruff
```

| Thư viện | Vai trò |
|---|---|
| FastAPI ≥ 0.135 | API; SSE bằng `EventSourceResponse` + `ServerSentEvent` (có từ 0.135) |
| uvicorn (trong `fastapi[standard]`) | Máy chủ chạy FastAPI |
| SQLAlchemy 2 (async) + asyncpg | Truy cập PostgreSQL |
| Alembic | Migration (thay đổi cấu trúc bảng có kiểm soát) |
| pydantic-settings | Đọc biến môi trường |
| httpx | Gọi core, đọc stream |
| google-genai | Thư viện chính thức của Google cho File Search |
| python-multipart | Nhận file tải lên |
| pytest, ruff | Test, kiểm tra code |

### 8.3. API cho web và hệ thống khác

MVP không có xác thực: mọi route `/api/*` gọi thẳng được (chỉ trong máy mình, xem 1.1).

**Đã đổi sau MVP:** có đăng nhập, cửa hàng và phân quyền; mọi route dưới đây kiểm phiên và chỉ thấy dữ liệu của cửa hàng đang làm việc. Route `/api/auth/*` (gồm `POST /api/auth/guest` tạo khách dùng thử), `/api/admin/*`, `GET /api/documents/demo` (tài liệu mẫu cho khách) ghi ở `docs/ke-hoach-dang-nhap-phan-quyen.md` (mục 4, 12).

| Route | Việc |
|---|---|
| `GET /api/models` | Lấy từ core `GET /models` |
| `GET /api/conversations` | Danh sách, mới nhất trước |
| `POST /api/conversations` | Tạo mới |
| `PATCH /api/conversations/{id}` | Đổi tên |
| `DELETE /api/conversations/{id}` | Xóa (kèm tin nhắn) |
| `GET /api/conversations/{id}/messages` | Tin nhắn |
| `POST /api/conversations/{id}/messages` | Gửi tin nhắn → **SSE** |
| `GET /api/documents` | Danh sách tài liệu (mọi kho) |
| `POST /api/documents` | Tải lên (multipart: `file`, `topic` tùy chọn, `store` tùy chọn; trống thì kho tạo đầu tiên, kho lạ hoặc chưa có kho trả 400) |
| `GET /api/stores` | Danh sách kho kèm số tài liệu, `enabled` |
| `POST /api/stores` | Tạo kho trên Google `{"display_name"}` (Google lỗi → 502) |
| `PATCH /api/stores/{id}` | Đổi tên hiển thị, bật/tắt `{"display_name"?, "enabled"?}` |
| `DELETE /api/stores/{id}` | Xóa kho trên Google (`force`, kèm tài liệu) và tài liệu của kho trong bảng |
| `DELETE /api/documents/{id}` | Xóa khỏi kho và bảng |
| `GET /api/health` | api, db, core còn sống |

**Gửi tin nhắn** (`POST /api/conversations/{id}/messages`, body `{"message", "mode", "model", "thinking_level", "web_search", "regenerate"}`; `regenerate` là nút Tạo lại: trả lời lại câu hỏi cuối, không lưu câu hỏi trùng):

1. Lưu tin nhắn người dùng.
2. Lấy `HISTORY_TURNS` lượt gần nhất có `status = done` (chỉ phần chữ).
3. Gọi core `POST /answer` bằng httpx (stream), gửi kèm các kho đang bật.
4. Gửi `start` `{"conversation_id", "user_message_id", "assistant_message_id"}`, rồi chuyển tiếp nguyên từng sự kiện của core.
5. Hết luồng: lưu câu trả lời, nguồn, token, độ trễ, `status`:
   - `done`: xong bình thường;
   - `stopped`: người dùng bấm Dừng (giữ phần chữ đã nhận);
   - `error`: lỗi; câu báo lỗi lưu ở cột `error` để mở lại hội thoại vẫn thấy đúng nguyên nhân.
6. Tin nhắn đầu tiên của hội thoại: đặt tiêu đề = câu hỏi, dài quá 60 ký tự thì cắt ở khoảng trắng gần nhất và thêm "…" (không gọi thêm LLM).

### 8.4. Bảng dữ liệu

| Bảng | Cột |
|---|---|
| `conversations` | `id` (uuid), `title`, `created_at`, `updated_at` |
| `messages` | `id`, `conversation_id`, `role` (`user`/`assistant`), `content`, `mode`, `model`, `thinking_level`, `source`, `files` (jsonb), `links` (jsonb), `search_suggestions`, `input_tokens`, `output_tokens`, `thought_tokens`, `latency_ms`, `status` (`done`/`stopped`/`error`), `error`, `created_at` |
| `stores` | `id`, `name` (`fileSearchStores/...`, duy nhất), `display_name`, `enabled`, `created_at` |
| `documents` | `id`, `display_name`, `topic`, `store`, `gemini_document_name`, `size_bytes`, `status` (`processing`/`ready`/`failed`), `created_at` |

### 8.5. Tải tài liệu lên

1. Nhận file và kho đích, ghi bảng `documents` với `status = processing`.
2. Tác vụ nền: `client.file_search_stores.upload_to_file_search_store(file, file_search_store_name, config={display_name, mime_type, custom_metadata})` → chờ `operation.done` → lưu `operation.response.document_name` vào `gemini_document_name`, `status = ready` (lỗi thì `failed`). (Cách `files.upload` + `import_file` làm mất tên file trên store, đã thử ở bước 0.) Đường này chỉ nhận một số kiểu tệp (gọi thật 17/12/2026: PDF, text, Markdown, HTML; từ chối CSV, JSON, Word, Excel với lỗi 400), nên trước khi nạp `services/convert.py` đổi Word (.docx), Excel (.xlsx), CSV sang Markdown, mỗi dòng bảng ghi kèm tên cột; JSON gửi như chữ thường; định dạng khác báo 400 ngay khi tải lên.
3. Trang Tài liệu tự làm mới để thấy trạng thái.
4. `documents.list(parent=store)`, `documents.delete(name=..., config={"force": True})` (đã xác nhận ở bước 0).
5. Khi api khởi động: bảng `stores` còn trống (lần đầu, hoặc nâng cấp từ bản dùng `FILE_SEARCH_STORES`) thì nhận mọi kho đã có trên Google của API key (`file_search_stores.list()`). Rồi đồng bộ tài liệu với mọi kho trong bảng: thêm tài liệu có trên kho mà bảng chưa có; bỏ tài liệu `ready` không còn trên kho nào (xóa thẳng trên Google); tài liệu kẹt `processing` (api khởi động lại giữa chừng) chuyển `failed`.
6. Tạo/xóa kho: `file_search_stores.create(config={"display_name"})`, `file_search_stores.delete(name, config={"force": True})` (đã gọi thật khi thử nhiều kho, CLAUDE.md điểm 6.6).

---

## 9. Khối web (React)

### 9.1. Công nghệ

| Thư viện | Vai trò |
|---|---|
| React 19 + TypeScript + Vite | Khung ứng dụng; tạo bằng `npm create vite@latest -- --template react-ts` (cần Node 20.19+ hoặc 22.12+) |
| Tailwind CSS + shadcn/ui | Giao diện (chỉ theme sáng, nền trắng; màu, font ghi ở `web/DESIGN.md`) |
| assistant-ui | Khung chat: danh sách tin nhắn, ô nhập, stream, tự cuộn, Markdown, code, sao chép, tạo lại, dừng. Nối backend riêng bằng `LocalRuntime` + `ChatModelAdapter` (một hàm gọi `fetch` tới api) |
| eventsource-parser | Đọc SSE từ `fetch` + `ReadableStream` (vì `EventSource` chỉ hỗ trợ GET) |
| TanStack Query | Lấy và làm mới danh sách hội thoại, tài liệu, model |
| React Router | Trang chat, trang tài liệu |

**Rủi ro:** assistant-ui còn đổi API giữa các bản (0.14 → 0.15) → khóa phiên bản; kiểm tra ở bước 3 cách nạp tin nhắn cũ vào `LocalRuntime` (nếu không được thì dùng `ExternalStoreRuntime`). Nếu không hợp, tự làm bằng `react-markdown` + `remark-gfm` + `rehype-highlight` (thêm khoảng nửa ngày).

### 9.2. Giao diện

| Phần | Nội dung |
|---|---|
| Thanh bên trái | Nút "Cuộc trò chuyện mới"; danh sách hội thoại (đổi tên, xóa); mục "Tài liệu"; thu gọn được trên điện thoại. Không có chế độ tối (chủ dự án yêu cầu 16/12/2026) |
| Khung giữa | Tin nhắn Markdown, code tô màu + nút sao chép; chữ chạy dần; trạng thái "Đang tìm trong tài liệu..."; nút Dừng, Tạo lại, Sao chép |
| Ô nhập | Tự giãn; Enter gửi, Shift+Enter xuống dòng; chọn model, mức suy luận (đổi theo model); chọn chế độ Tài liệu / Chat tự do; công tắc Tìm web |
| Dưới câu trả lời | Thẻ nguồn: "📄 chinh-sach-doi-tra.md · tr.3" hoặc "🌐 tiêu đề trang" (mở tab mới, `rel="noopener"`), Search Suggestions chèn nguyên văn trong khung riêng; dòng nhỏ: model · mức suy luận · thời gian · token |
| Lỗi | Thông báo `error.message` + nút Thử lại |
| Trang Tài liệu | Kéo thả tải lên, chọn chủ đề; bảng tài liệu với trạng thái (đang nạp / sẵn sàng / lỗi), nút xóa |
| Dòng nhắc | "AI có thể sai. Hãy kiểm tra thông tin quan trọng. Nội dung được xử lý bởi Google Gemini." |

### 9.3. Cấu trúc `web/src/`

```text
components/chat/      Thread, Message, Composer, ModelPicker, SourceCards
components/sidebar/   ConversationList
pages/                ChatPage, DocumentsPage
lib/api.ts            gọi api, đọc SSE
lib/runtime.ts        ChatModelAdapter nối assistant-ui với api
```

---

## 10. Docker và lộ trình

### 10.1. Docker Compose

| Service | Image | Cách build | Mở ra ngoài |
|---|---|---|---|
| `web` | caddy | Tầng node `npm ci && npm run build` → chép `dist/` vào Caddy | Cổng 8080, chỉ trên `127.0.0.1` |
| `api` | python:3.12-slim | uv chính thức, `uv sync --frozen --no-dev`; khởi động: `alembic upgrade head` rồi uvicorn | Không |
| `core` | distroless/cc-debian12:nonroot | cargo-chef (planner → cook → build), cùng phiên bản Rust mọi tầng | Không |
| `db` | postgres:17 | Volume `db-data`, healthcheck `pg_isready` | Không |

- Một file `compose.yaml`, một file `.env` ở thư mục gốc.
- Khi phát triển: `docker compose watch` (khai báo `develop.watch` trong `compose.yaml` ở bước 4).
- Test đơn vị chạy trực tiếp: `cargo test` (core), `uv run pytest` (api).
- Theo `rules.md`: không sinh thêm container/image thử nghiệm; xong thì `docker image prune` dọn image cũ.

### 10.2. Các bước

| Bước | Thời gian | Việc | Xong khi |
|---|---|---|---|
| 0 | ½ ngày | Cài Rust, Node, uv, Docker Desktop; tạo API key; tạo store và nạp tài liệu mẫu bằng script Python tạm (google-genai); `curl` 4 loại request (docs, web, chat stream, docs stream) với 2–3 model, các mức suy luận; lưu vào `core/tests/fixtures/`; đóng các điểm ở 6.6 | Biết chắc tên trường, mã model, mức suy luận; `core/config.toml` điền đúng |
| 1 | 1 ngày | **core**: config, provider, gemini (test bằng fixtures), answer, route | `cargo test` qua; `curl` `POST /answer` đúng cho docs / web / none / clarify / blocked / chat |
| 2 | 1 ngày | **api**: config, db, models + migration, routers, core_client, file_search | Tạo hội thoại, gửi tin nhận SSE, lịch sử lưu đúng, tải tài liệu lên được (thử bằng `curl`) |
| 3 | 1–1,5 ngày | **web**: tạo dự án Vite, Tailwind, shadcn/ui, assistant-ui; trang chat, trang tài liệu | Chat như ChatGPT trên trình duyệt (chạy `npm run dev` với proxy `/api` sang api) |
| 4 | ½ ngày | 3 Dockerfile, hoàn thiện `compose.yaml` + `develop.watch` | `docker compose up --build` chạy cả hệ thống tại http://localhost:8080 |
| 5 | ½–1 ngày | `run_eval.py`, chạy bộ 40 câu, chỉnh prompt/tài liệu; `README.md`; dọn image | Đạt ngưỡng 4.3; người khác làm theo README chạy được |

Mỗi bước là một nhánh `feature/...`, xong merge vào `main` và push (rules.md mục 5.2).

### 10.3. Khi gặp sự cố

| Sự cố | Xử lý |
|---|---|
| Interactions báo lỗi tên trường | Sửa theo thông báo 400; quá 30 phút → phương án 7.6 |
| Model không hỗ trợ một mức suy luận | Bỏ mức đó khỏi `thinking_levels` trong `core/config.toml` |
| Câu có trong tài liệu nhưng báo "không có" | Kiểm tra tài liệu theo 3.3; thử model/mức suy luận cao hơn |
| Lỗi 429 | Giới hạn gói miễn phí; chờ hoặc gắn thanh toán |
| Google Search không chạy ở gói miễn phí | Gắn thanh toán; trong lúc đó tắt `web_fallback` |
| Chữ không chạy dần mà hiện một lần | Kiểm tra `flush_interval -1` trong Caddyfile và việc chuyển tiếp từng sự kiện ở api |
| assistant-ui không hợp | Tự làm khung chat (mục 9.1) |

---

## 11. Kịch bản demo và tiêu chí hoàn thành

| # | Kịch bản | Kết quả đúng |
|---|---|---|
| 1 | Mở http://localhost:8080 | Vào thẳng trang chat, không phải đăng nhập (bản MVP; nay phải đăng nhập, xem `docs/ke-hoach-dang-nhap-phan-quyen.md`) |
| 2 | Chế độ Tài liệu: hỏi câu có trong tài liệu | Trả lời đúng + thẻ nguồn file |
| 3 | Hỏi tiếp câu phụ thuộc câu trước | Hiểu đúng ngữ cảnh |
| 4 | "Cái này bao nhiêu?" | Bot hỏi lại |
| 5 | Câu ngoài tài liệu, bật Tìm web | Nhãn "Thông tin từ web" + link + Search Suggestions |
| 6 | Câu 5 khi tắt Tìm web | "Tài liệu chưa có thông tin này"; **không bịa** |
| 7 | Câu có từ khóa cấm | Từ chối |
| 8 | Đổi model Flash-Lite → Pro, `low` → `high`, hỏi lại câu 2 | Vẫn đúng; dòng thông tin đổi (chậm hơn, nhiều token hơn) |
| 9 | Chat tự do: "Viết đoạn code Python đọc file CSV" | Chữ chạy dần, code tô màu, nút sao chép; bấm Dừng giữa chừng thì dừng ngay |
| 10 | Tải một tài liệu mới trên trang Tài liệu, hỏi về nội dung đó | Trạng thái chuyển sang sẵn sàng; câu trả lời trích đúng file mới |
| 11 | Tải lại trang, mở hội thoại cũ | Tin nhắn, nguồn vẫn còn |
| 12 | `eval/run_eval.py` gọi API | Chạy được, ra `eval/results.csv` |
| 13 | `docker compose down` rồi `up` | Dữ liệu còn nguyên (volume) |

**Hoàn thành khi:**

- [ ] 13 kịch bản đạt
- [ ] Bộ 40 câu đạt ngưỡng mục 4.3
- [ ] API key Gemini không xuất hiện ở trình duyệt (tab Network, mã nguồn trang)
- [ ] Chỉ cổng của `web` mở, và chỉ trên `127.0.0.1`
- [ ] `cargo test`, `cargo clippy -- -D warnings`, `uv run pytest`, `ruff check`, `npm run build` đều qua
- [ ] `README.md` đủ: cài đặt, `.env`, chạy, tải tài liệu, chạy eval

---

## 12. Chi phí

| Hạng mục | Ước tính |
|---|---|
| Nạp tài liệu (vài trăm trang) | Vài cent, một lần |
| Lưu trữ tài liệu | Miễn phí |
| Một câu docs với Flash-Lite (~3.000 token vào, ~300 ra; 0,30 / 2,50 USD mỗi 1 triệu token) | ≈ 0,0017 USD (≈ 45 đồng) |
| Cùng câu với 3.8 Flash (0,75 / 3,75 USD; giá đến 31/12/2026, từ 01/01/2027 tăng gấp đôi) | ≈ 0,0034 USD |
| Google Search | 5.000 truy vấn/tháng miễn phí, sau đó 14 USD/1.000 |
| Demo + chạy eval vài lần | Dưới 1 USD |

Token thật xem trong bảng `messages`.

---

## 13. Sau MVP

1. Stream cả chế độ docs (nếu bước 0 xác nhận trích dẫn có trong stream)
2. ~~Đăng nhập, tài khoản người dùng, hội thoại riêng theo người~~ (đã làm 17/12/2026); khóa API cho hệ thống khác
3. Nhiều doanh nghiệp: mỗi doanh nghiệp một store, một khóa, hạn mức riêng
4. Rate limit, trần chi tiêu, làm sạch thông tin cá nhân, cache
5. Provider OpenAI, Anthropic qua trait `ChatProvider`
6. Đính kèm file/ảnh vào tin nhắn
7. VPS, tên miền, CI/CD (GitHub Actions)
8. **Trước khi có người dùng thật:** gắn thanh toán; thông báo xử lý dữ liệu; Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15 và Nghị định 356/2025/NĐ-CP; không dùng cho y tế, người dưới 18 tuổi theo điều khoản Gemini API. Chi tiết ở `ke-hoach-san-pham-day-du.md` mục 9.

---

## 14. Nguồn

**Gemini API**
- File Search: https://aistudio.google.com/docs/file-search
- Google Search grounding: https://aistudio.google.com/docs/google-search
- Streaming: https://aistudio.google.com/docs/streaming
- Interactions API: https://aistudio.google.com/api-reference/interactions-api/create-interaction
- Điều khoản: https://ai.google.dev/gemini-api/terms · Bảng giá: https://ai.google.dev/gemini-api/docs/pricing

**FastAPI, Python**
- SSE (từ 0.135): https://fastapi.tiangolo.com/tutorial/server-sent-events/ · https://fastapi.tiangolo.com/reference/sse/
- Docker: https://fastapi.tiangolo.com/deployment/docker/
- uv + FastAPI: https://docs.astral.sh/uv/guides/integration/fastapi/

**React**
- Vite: https://vite.dev/guide/
- assistant-ui, backend riêng: https://www.assistant-ui.com/docs/runtimes/custom/overview

**Rust, Docker, Caddy**
- axum 0.8 SSE: https://docs.rs/crate/axum/0.8.9/source/src/response/sse.rs
- eventsource-stream: https://docs.rs/crate/eventsource-stream/0.2.2
- cargo-chef: https://docs.rs/crate/cargo-chef/latest
- Rust + distroless: https://vercel.com/kb/guide/deploy-rust-on-vercel-with-docker
- Caddy `handle`: https://caddyserver.com/docs/caddyfile/directives/handle
