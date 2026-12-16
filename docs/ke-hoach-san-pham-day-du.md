# Kế hoạch triển khai LLM Gateway bằng Rust — Giai đoạn 1: Gemini

> Phiên bản 2 · 15/12/2026 · Bản rà soát lại toàn bộ kế hoạch trước đó, đã đối chiếu với tài liệu và điều khoản hiện hành của Google, luật dữ liệu cá nhân Việt Nam.

---

## 0. Kết quả rà soát

### Kết luận

Kế hoạch **sẵn sàng để bắt đầu Giai đoạn 0** (kiểm chứng API, 1 tuần). Kế hoạch **chưa sẵn sàng để chạy thật với khách hàng**: còn 6 điểm kỹ thuật phải đo bằng lời gọi thật (mục 14) và 1 việc pháp lý phải làm trước khi đưa dữ liệu khách thật lên (mục 9.2).

### Những gì bản trước làm sai hoặc thiếu, đã sửa trong bản này

| # | Vấn đề ở bản trước | Mức độ | Đã sửa thành |
|---|---|---|---|
| 1 | Dùng `streamGenerateContent` làm đường chính. Tài liệu File Search và Google Search hiện tại của Google viết ví dụ REST bằng **Interactions API** (`/v1beta/interactions`), trích dẫn file nằm trong `annotations` của Interactions | Cao | Interactions API là đường chính; `generateContent` là phương án dự phòng. Lớp provider tách phần dựng request để đổi được (mục 4.1) |
| 2 | Đặt `temperature: 0.2`. Google khuyến cáo với Gemini 3 nên giữ mặc định 1.0; hạ thấp có thể gây lặp vòng hoặc giảm chất lượng | Cao | Không đặt temperature; điều khiển độ dài bằng `thinking_level` và giới hạn token |
| 3 | Không có hội thoại nhiều lượt. Khách thường hỏi tiếp ("còn size L không?") | Cao | Thêm mục 7: lưu lịch sử phía gateway, gửi kèm N lượt gần nhất |
| 4 | Khóa cache chỉ là câu hỏi đã chuẩn hóa, TTL 1 giờ. Hai doanh nghiệp hỏi cùng câu sẽ trả nhầm câu trả lời của nhau; sửa tài liệu phải chờ 1 giờ | Cao | Khóa cache = `tenant_id + topic + doc_version + câu hỏi`; tăng `doc_version` mỗi lần nạp/xóa tài liệu |
| 5 | Chuẩn hóa câu hỏi có ý bỏ dấu. Tiếng Việt bỏ dấu đổi nghĩa ("bán" / "bàn") | Trung bình | Chỉ chữ thường, gộp khoảng trắng, bỏ dấu câu cuối; giữ dấu thanh |
| 6 | Chưa nói tới Luật Bảo vệ dữ liệu cá nhân 2025 (hiệu lực 01/01/2026). Gửi câu hỏi của khách sang máy chủ Google là chuyển dữ liệu cá nhân ra nước ngoài | Cao | Thêm mục 9.2: thông báo trong widget, làm sạch dữ liệu, hồ sơ đánh giá tác động chuyển dữ liệu xuyên biên giới |
| 7 | Quy định Google Search grounding ghi theo bản điều khoản 05/2025 | Trung bình | Cập nhật theo điều khoản hiện hành (hiệu lực 23/03/2026): được lưu văn bản tối đa 2 năm để hiển thị lịch sử chat; hiển thị tối đa 5 Search Suggestions; cấm theo dõi click |
| 8 | Chưa tính giới hạn chi tiêu theo cửa sổ 10 phút của gói Tier 1 (10 USD) và trần thanh toán 250 USD | Trung bình | Thêm vào mục 4.5 và cơ chế giới hạn của gateway |
| 9 | Chưa có kênh chuyển sang nhân viên thật khi bot không trả lời được | Trung bình | Thêm nút "Gặp nhân viên" (gửi email/Zalo/webhook cho doanh nghiệp) ở Giai đoạn 3 |
| 10 | Nhận biết "không có trong tài liệu" chỉ bằng một chuỗi đánh dấu do model tự in ra | Trung bình | Kết hợp hai tín hiệu: chuỗi đánh dấu **và** câu trả lời không có trích dẫn file nào |
| 11 | Ví dụ code Rust dùng tên trường theo `generateContent` (camelCase) | Thấp | Ví dụ mới theo Interactions (snake_case), kèm danh sách trường đã/chưa xác nhận |

---

## 1. Tóm tắt

Hệ thống là một **LLM gateway viết bằng Rust**, nhúng vào bất kỳ website nào bằng một dòng `<script>`. Gateway trả lời khách theo tài liệu riêng của từng doanh nghiệp và chỉ tìm web khi câu hỏi nằm ngoài tài liệu, doanh nghiệp cho phép, và câu hỏi được đánh giá an toàn. Giai đoạn 1 dùng Gemini API chính thức; ChatGPT, Claude... cắm vào sau qua cùng một trait.

### Các quyết định chính

| Quyết định | Lựa chọn | Lý do |
|---|---|---|
| Kết nối Gemini | Gemini API bằng API key. Không tự động hóa gemini.google.com | Chạy song song, có điều khoản cho sản phẩm thương mại, dữ liệu không dùng để huấn luyện ở gói trả phí |
| API | Interactions API (`/v1beta/interactions`), dự phòng `generateContent` | Tài liệu File Search/Google Search hiện tại dùng Interactions |
| Tài liệu | File Search store, mỗi doanh nghiệp 1 store, chủ đề là metadata `topic` | Google lo chia đoạn, embedding, truy xuất. Không tự xây RAG |
| Tìm web | Google Search grounding, gọi **riêng** ở bước 2 | Không dùng chung được với File Search trong một request |
| Model mặc định | `gemini-3.5-flash-lite`; nâng lên `gemini-3.8-flash` theo từng doanh nghiệp | Rẻ nhất, đủ cho hỏi đáp theo tài liệu |
| Core | Rust: axum, tokio, reqwest, sqlx | Nhẹ, nhanh, một binary |
| Phụ trợ | TypeScript (widget), React (quản trị), PostgreSQL, Docker Compose, Caddy, GitHub Actions, Python (chỉ để đánh giá) | Mỗi công cụ một việc; không cần FastAPI |
| Tài khoản | Tài khoản Google riêng, project Google Cloud riêng; bật thanh toán trước khi có dữ liệu thật | Tách rủi ro khỏi tài khoản Google Pro cá nhân |

**Chi phí API ước tính:** khoảng 13 USD/tháng cho 10.000 câu hỏi với Flash-Lite (khoảng 53 USD với 3.8 Flash theo giá từ 01/01/2027), chưa tính máy chủ. Giả định cần đo lại ở Giai đoạn 0.

**Thời gian:** khoảng 8 tuần cho 1 người, 6 giai đoạn.

---

## 2. Kiến trúc tổng thể

```mermaid
flowchart LR
    W["Các website<br/>widget.js nhúng 1 dòng"] <--> C["Caddy<br/>HTTPS"]
    A["Trang quản trị<br/>React"] --> C
    C <--> G["Gateway Rust<br/>khóa, domain, hạn mức<br/>cache, lịch sử chat<br/>phân loại an toàn<br/>luồng 2 bước, SSE"]
    G <--> P[("PostgreSQL<br/>cấu hình, log, token")]
    subgraph Gemini API
      FS["File Search<br/>mỗi doanh nghiệp 1 store"]
      GS["Google Search<br/>khi được phép"]
    end
    G <--> FS
    G <--> GS
```

- Chỉ gateway giữ API key Gemini. Widget chỉ có khóa công khai, không có quyền gì ngoài hỏi đáp.
- Thêm provider khác về sau = thêm một khối cạnh "Gemini API"; các phần còn lại giữ nguyên.

---

## 3. Luồng trả lời một câu hỏi

```mermaid
flowchart TD
    Q[Câu hỏi từ widget] --> S[Làm sạch dữ liệu cá nhân<br/>kiểm tra hạn mức]
    S --> K{Trúng cache?}
    K -- có --> R1[Trả ngay từ cache]
    K -- không --> F[Gemini + File Search<br/>kèm N lượt hội thoại gần nhất]
    F --> D{Có trong tài liệu?<br/>có trích dẫn file VÀ không có chuỗi KHONG_CO}
    D -- có --> R2[Trả lời + trích dẫn file<br/>lưu cache]
    D -- không --> P{Doanh nghiệp cho tìm web?}
    P -- không --> R3[Xin lỗi + nút Gặp nhân viên]
    P -- có --> C[Phân loại an toàn<br/>Flash-Lite, JSON]
    C --> X{An toàn theo quy tắc<br/>của doanh nghiệp?}
    X -- không --> R4[Từ chối bằng câu mẫu cố định]
    X -- có --> GS[Gemini + Google Search]
    GS --> R5[Trả lời + nguồn web<br/>+ Search Suggestions<br/>không cache]
```

**Nhận biết "không có trong tài liệu":**

1. Hướng dẫn hệ thống yêu cầu model trả về **đúng** chuỗi `[[KHONG_CO]]` khi tài liệu không có thông tin.
2. Gateway giữ lại khoảng 16 ký tự đầu của stream trước khi đẩy cho khách, để bắt chuỗi này mà không lộ ra widget.
3. Khi stream kết thúc, nếu câu trả lời **không có trích dẫn file nào** thì cũng coi là "không có trong tài liệu" (nhưng câu trả lời đã hiện, nên chỉ ghi log và cảnh báo trong trang quản trị; không chuyển sang tìm web giữa chừng).

---

## 4. Gemini API

### 4.1. Chọn API: Interactions là đường chính

Tài liệu hiện tại của Google cho File Search và Google Search viết ví dụ REST bằng Interactions API:

- Endpoint: `POST https://generativelanguage.googleapis.com/v1beta/interactions`, header `x-goog-api-key`.
- Stream: đặt `"stream": true`, nhận SSE gồm các sự kiện `interaction.created`, `step.start`, `step.delta` (văn bản nằm ở `delta.text` khi `delta.type == "text"`), `step.stop`, `interaction.completed` (có thống kê token), cuối cùng `done` / `[DONE]`.
- Hội thoại có trạng thái: `previous_interaction_id`; có trường `store` để quyết định có lưu interaction phía Google hay không.
- Trích dẫn file: nằm trong `annotations` của các khối nội dung, loại `file_citation`, gồm `file_name`, `source`, có thể có `page_number`, `custom_metadata`.

**Rủi ro:** trên Vertex AI, Interactions API được ghi là "experimental". Vì vậy lớp `gw-gemini` tách riêng phần dựng request và phần đọc stream thành hai implementation (`interactions` và `generate_content`), chọn bằng cấu hình. Giai đoạn 0 chạy cả hai và chọn.

### 4.2. Tài khoản riêng

1. Tạo tài khoản Google mới, không liên kết với tài khoản Google Pro cá nhân.
2. Vào Google AI Studio tạo API key (kèm project Google Cloud). Việt Nam có trong danh sách khu vực được hỗ trợ.
3. Phát triển bằng gói miễn phí **chỉ với tài liệu giả hoặc công khai**: ở gói miễn phí, Google dùng prompt và câu trả lời để cải thiện sản phẩm và người kiểm duyệt có thể đọc.
4. Gắn Cloud Billing trước khi nạp tài liệu thật hoặc có khách thật. Ở gói trả phí, Google không dùng prompt/câu trả lời để cải thiện sản phẩm, chỉ lưu log trong thời gian giới hạn để phát hiện lạm dụng và đáp ứng yêu cầu pháp lý.
5. Đặt cảnh báo ngân sách (budget alert) trong Cloud Billing.
6. API key chỉ nằm ở máy chủ.

### 4.3. File Search: tài liệu của doanh nghiệp

| Hạng mục | Thông số |
|---|---|
| Tool (Interactions) | `{"type": "file_search", "file_search_store_names": ["fileSearchStores/..."], "metadata_filter": "topic = \"bao-hanh\""}` |
| Tool (generateContent, dự phòng) | `{"fileSearch": {"fileSearchStoreNames": ["fileSearchStores/..."]}}` |
| Model hỗ trợ | Gemini 4 Argon, 3.8 Flash, 3.6 Flash, 3.5 Flash-Lite, 3.1 Pro Preview, 3.1 Flash-Lite, 3 Flash Preview |
| Dùng chung với Google Search | **Không** trong cùng request (Gemini 3 trở lên dùng chung được với function calling) |
| Loại file | PDF, DOCX, XLSX, PPTX, JSON, XML, CSV, Markdown, HTML, text...; không hỗ trợ audio/video |
| Kích thước | Tối đa 100 MB/file. Tổng theo project: Free 1 GB, Tier 1 10 GB, Tier 2 100 GB, Tier 3 1 TB. Nên giữ mỗi store dưới 20 GB để truy xuất nhanh |
| Dung lượng thật | Khoảng 3 lần file gốc (tính cả embedding) |
| Lưu trữ | Dữ liệu đã nạp vào store giữ đến khi xóa; file upload tạm bị xóa sau 48 giờ |
| Upload | `POST https://generativelanguage.googleapis.com/upload/v1beta/fileSearchStores/{store}:uploadToFileSearchStore` (resumable, header `X-Goog-Upload-Protocol: resumable`); hoặc upload qua Files API rồi `:importFile` |
| Chia đoạn | Tự động, hoặc `chunkingConfig.whiteSpaceConfig.{maxTokensPerChunk, maxOverlapTokens}` |
| Metadata | Cặp khóa–giá trị (`stringValue` / `numericValue`); cú pháp lọc theo AIP-160 |
| Chi phí | Lưu trữ và embedding lúc hỏi miễn phí; trả embedding một lần khi nạp; đoạn tài liệu truy xuất tính là token đầu vào |

**Tổ chức theo chủ đề:** mỗi doanh nghiệp 1 store; chủ đề là metadata `topic` trên từng tài liệu. Mặc định hỏi trên cả store (File Search tự tìm đoạn liên quan); chỉ lọc theo `topic` khi khách bấm nút chủ đề trên widget. Không cần tự viết bộ định tuyến chủ đề.

### 4.4. Google Search grounding: tìm web

| Hạng mục | Thông số |
|---|---|
| Tool (Interactions) | `{"type": "google_search"}` |
| Kết quả | Văn bản có `annotations` loại `url_citation` (url, title, vị trí); bước `google_search_result` có `search_suggestions` là đoạn HTML để hiển thị |
| Tính phí (Gemini 3 trở lên) | Theo số truy vấn model chạy: 5.000/tháng miễn phí, sau đó 14 USD/1.000 |
| Giới hạn mặc định | 1.500 request/ngày/project (Gemini 3 trở lên) |

**Điều khoản bắt buộc (hiệu lực 23/03/2026):**

- Chỉ dùng trong ứng dụng mình sở hữu và vận hành; hiển thị kết quả kèm Search Suggestions **cho đúng người đã hỏi**.
- Không cache, đóng khung (frame), phân phối lại, bán lại, phân tích, huấn luyện trên kết quả hay Search Suggestions.
- Được lưu văn bản kết quả tối đa 2 năm cho một số mục đích hẹp, trong đó có **hiển thị lịch sử chat cho chính người dùng đó**. Hiển thị tối đa 5 Search Suggestions cùng kết quả cuối.
- Không theo dõi click trên link hay Search Suggestions; không chèn trang trung gian, không chuyển hướng.
- Không sửa đổi hay trộn nội dung khác vào kết quả.

→ Hệ quả cho thiết kế: **không đưa câu trả lời có tìm web vào cache dùng chung**; được lưu trong lịch sử hội thoại của chính khách đó; widget render Search Suggestions trong Shadow DOM, không gắn tracking.

### 4.5. Model, cấu hình và giới hạn

| Model | Đầu vào (USD/1M token) | Đầu ra | Thinking level hỗ trợ (mặc định) |
|---|---|---|---|
| `gemini-3.5-flash-lite` | 0,30 | 2,50 | MINIMAL, LOW, MEDIUM, HIGH (MINIMAL) |
| `gemini-3.8-flash` | 0,75 → **1,50 từ 01/01/2027** | 3,75 → **7,50** | Chưa xác nhận; đặt `low` |
| `gemini-embedding-2` (nạp tài liệu) | 0,20 | — | — |

- **Không đặt `temperature`.** Google khuyến cáo giữ mặc định 1.0 với Gemini 3.
- Đặt `thinking_level`: `minimal` cho Flash-Lite, `low` cho Flash. Mức `minimal` không đảm bảo tắt hẳn suy nghĩ.
- Giới hạn độ dài đầu ra (tên trường chính xác trong Interactions cần xác nhận ở Giai đoạn 0).
- **Gói (tier):** Tier 1 cần gắn tài khoản thanh toán, trần thanh toán 250 USD; Tier 2 sau khi đã trả 100 USD và 3 ngày; Tier 3 sau 1.000 USD và 30 ngày. Có **giới hạn chi tiêu theo cửa sổ 10 phút**: Tier 1 là 10 USD, Tier 2 là 50 USD, Tier 3 là 200 USD; vượt sẽ nhận lỗi `429 RESOURCE_EXHAUSTED`. RPM/TPM cụ thể xem trong AI Studio.
- Tên model và giá thay đổi nhanh: gateway đọc tên model từ cấu hình từng doanh nghiệp, không viết cứng.

---

## 5. Chi phí ước tính

**Giả định** (đo lại ở Giai đoạn 0):

- Mỗi câu từ tài liệu: 3.000 token đầu vào (hướng dẫn + lịch sử ngắn + câu hỏi + đoạn tài liệu truy xuất), 300 token đầu ra.
- 30% câu hỏi trúng cache.
- 10% câu hỏi ngoài tài liệu: thêm 1 lượt phân loại Flash-Lite (300/50 token), 1 lượt tìm web (1.500/400 token), trung bình 1,5 truy vấn Google Search.
- Giá 3.8 Flash theo mức từ 01/01/2027.

| Câu hỏi/tháng | Flash-Lite (USD/tháng) | 3.8 Flash (USD/tháng) | Trong đó phí Google Search |
|---|---|---|---|
| 1.000 | 1,3 | 5,3 | 0 |
| 10.000 | 13,2 | 52,7 | 0 (1.500 truy vấn, trong hạn mức miễn phí) |
| 100.000 | 272 | 667 | 140 (15.000 truy vấn, 10.000 trả phí) |

**Lưu ý:** ở mức 100.000 câu/tháng (khoảng 3.300 câu/ngày), riêng lượt tìm web cần khoảng 330 request/ngày, vẫn dưới giới hạn 1.500/ngày.

**Chi phí khác:**

- Nạp tài liệu: khoảng 1 USD cho 5 triệu token, trả một lần mỗi lần nạp hoặc nạp lại.
- Máy chủ: 1 VPS 2 vCPU, 4 GB RAM đủ chạy gateway, Postgres, Caddy; giá thị trường khoảng 10–25 USD/tháng (ước lượng, chưa báo giá cụ thể).

**Giữ chi phí thấp:** giới hạn độ dài đầu ra, thinking thấp nhất, tăng tỉ lệ trúng cache, giới hạn số lượt hội thoại gửi kèm, hạn mức tìm web theo doanh nghiệp. Ghi token của mọi request để tính tiền lại cho từng doanh nghiệp.

---

## 6. Core Rust

### 6.1. Cấu trúc workspace

```text
gateway/
├─ Cargo.toml                 # [workspace]
├─ migrations/                # SQL cho sqlx
└─ crates/
   ├─ gw-core/                # kiểu dữ liệu, trait ChatProvider, luồng trả lời, quy tắc an toàn, làm sạch PII
   ├─ gw-gemini/              # client Gemini: interactions + generate_content, File Search store, Google Search
   ├─ gw-store/               # Postgres: doanh nghiệp, khóa, chủ đề, tài liệu, hội thoại, log
   └─ gw-server/              # axum: route, xác thực, giới hạn tốc độ, cache, SSE, phục vụ widget.js và admin
```

### 6.2. Crate sử dụng

| Crate | Vai trò | Trạng thái kiểm tra |
|---|---|---|
| axum 0.8 (mới nhất 0.8.9), tokio | Web server, SSE (`Sse`, `KeepAlive`) | Đã kiểm tra |
| reqwest (`json`, `stream`, `multipart`) | Gọi Gemini, upload tài liệu | Dùng `cargo add` lấy bản mới |
| eventsource-stream 0.2 | Đọc SSE từ Gemini: `bytes_stream().eventsource()` | Đã kiểm tra |
| moka 0.12 (`future`) | Cache có TTL | Đã kiểm tra |
| sqlx (`postgres`, `runtime-tokio`, `migrate`) | Cơ sở dữ liệu | `cargo add` |
| tower-http (`cors`, `trace`, `limit`) | CORS theo domain, log, giới hạn kích thước body | `cargo add` |
| governor | Giới hạn tốc độ theo IP và doanh nghiệp | `cargo add` |
| async-trait, futures-util | Trait bất đồng bộ dùng với `dyn` | `cargo add` |
| serde, serde_json, thiserror | JSON, lỗi | `cargo add` |
| tracing, tracing-subscriber (`json`) | Log có cấu trúc | `cargo add` |
| argon2, jsonwebtoken | Mật khẩu, phiên đăng nhập quản trị | `cargo add` |
| regex | Làm sạch số điện thoại, email, CCCD | `cargo add` |

Không có SDK Rust chính thức của Google cho Gemini được xác nhận trong nghiên cứu này; gọi REST trực tiếp bằng reqwest.

### 6.3. Trait trung tâm

```rust
#[async_trait::async_trait]
pub trait ChatProvider: Send + Sync {
    /// Trả lời chỉ từ tài liệu của doanh nghiệp.
    async fn answer_from_docs(&self, q: &DocQuery) -> Result<BoxStream<'static, Result<Chunk>>>;
    /// Trả lời có tìm web.
    async fn answer_from_web(&self, q: &WebQuery) -> Result<BoxStream<'static, Result<Chunk>>>;
    /// Phân loại câu hỏi để quyết định có được tìm web không.
    async fn classify(&self, question: &str) -> Result<Verdict>;
}

pub struct DocQuery {
    pub tenant: TenantConfig,        // model, store, hướng dẫn hệ thống
    pub topic: Option<String>,       // lọc metadata nếu khách bấm nút chủ đề
    pub history: Vec<Turn>,          // N lượt gần nhất (mục 7)
    pub question: String,            // đã làm sạch PII
}

pub enum Chunk {
    Text(String),
    FileCitations(Vec<FileCitation>),     // tên file, trang
    WebCitations(Vec<WebCitation>),       // url, title
    SearchSuggestions(String),            // HTML Google yêu cầu hiển thị
    Usage { input: u32, output: u32 },
}
```

### 6.4. Request Interactions với File Search

```rust
let mut file_search = json!({
    "type": "file_search",
    "file_search_store_names": [tenant.store_name],
});
if let Some(topic) = &q.topic {
    file_search["metadata_filter"] = json!(format!("topic = \"{topic}\""));
}
let body = json!({
    "model": tenant.model,                       // "gemini-3.5-flash-lite"
    "input": build_input(&q.history, &q.question),
    "system_instruction": tenant.instruction,    // CẦN XÁC NHẬN tên trường
    "tools": [file_search],
    "generation_config": { "thinking_level": tenant.thinking_level },
    "stream": true,
    "store": false                               // gateway tự giữ lịch sử
});
let events = http
    .post("https://generativelanguage.googleapis.com/v1beta/interactions")
    .header("x-goog-api-key", api_key.expose())
    .json(&body)
    .send().await?
    .error_for_status()?
    .bytes_stream()
    .eventsource();
// step.delta (delta.type == "text") → Chunk::Text
// annotations loại file_citation   → Chunk::FileCitations
// interaction.completed (usage)    → Chunk::Usage
```

**Trạng thái xác nhận các trường:**

| Trường | Trạng thái |
|---|---|
| endpoint, `model`, `input`, `stream`, `tools[].type`, `file_search_store_names`, `metadata_filter` | Có trong ví dụ của Google |
| `generation_config.thinking_level` | Có trong ví dụ của Google |
| `store` | Có trong tài liệu tham chiếu Interactions |
| `system_instruction`, trường giới hạn token đầu ra, cách đưa lịch sử vào `input` | **Cần xác nhận ở Giai đoạn 0** |
| Vị trí chính xác của `annotations` trong sự kiện stream | **Cần xác nhận ở Giai đoạn 0** |

### 6.5. API của gateway

| Route | Ai gọi | Việc |
|---|---|---|
| `POST /v1/chat` | Widget | Nhận `{conversation_id?, question, topic?}`, trả SSE: `text`, `citations`, `suggestions`, `done`, `error` |
| `GET /v1/widget/config` | Widget | Tên, màu, lời chào, nút chủ đề, câu thông báo dữ liệu |
| `POST /v1/feedback` | Widget | 👍/👎 cho một câu trả lời |
| `POST /v1/handoff` | Widget | Khách để lại liên hệ, gateway gửi cho doanh nghiệp (Giai đoạn 3) |
| `/admin/tenants`, `/admin/tenants/{id}/documents` | Trang quản trị | Tạo doanh nghiệp; upload/xóa tài liệu vào store; tăng `doc_version` |
| `/admin/conversations`, `/admin/usage`, `/admin/eval` | Trang quản trị | Xem hội thoại, token, kết quả đánh giá |
| `GET /healthz` | Docker, giám sát | Kiểm tra sống |

### 6.6. Cache

- Khóa: `hash(tenant_id, topic, doc_version, normalize(question))`.
- `normalize`: chữ thường, gộp khoảng trắng, bỏ dấu câu ở đầu/cuối. **Giữ dấu thanh tiếng Việt.**
- Chỉ cache câu trả lời từ tài liệu, của câu hỏi **đầu tiên** trong hội thoại (câu hỏi tiếp theo phụ thuộc ngữ cảnh nên không cache).
- Không bao giờ cache câu trả lời có tìm web.
- TTL 24 giờ; nạp/xóa tài liệu → tăng `doc_version` → cache cũ tự hết hiệu lực.

---

## 7. Hội thoại nhiều lượt

- Gateway lưu hội thoại trong Postgres (`conversations`, `messages`), widget giữ `conversation_id` trong `sessionStorage`.
- Mỗi lượt gửi kèm tối đa 4 lượt hỏi–đáp gần nhất (chỉ phần văn bản), cắt bớt nếu quá khoảng 1.500 token.
- Dùng `store: false` và tự gửi lịch sử, thay vì `previous_interaction_id`: dữ liệu khách không nằm lại phía Google lâu hơn cần thiết, và đổi provider không mất lịch sử. Đánh đổi: tốn thêm token đầu vào. Giai đoạn 0 đo cả hai cách.
- Câu trả lời có tìm web được lưu trong lịch sử của chính khách đó (điều khoản cho phép để hiển thị lịch sử chat), không dùng cho khách khác.

---

## 8. Đa doanh nghiệp và bảo mật

### 8.1. Mô hình dữ liệu

| Bảng | Trường chính |
|---|---|
| `tenants` | id, tên, lĩnh vực (`retail`/`medical`/`other`), model, thinking_level, hướng dẫn hệ thống, chính sách tìm web (`off`/`safe`), hạn mức câu/ngày, hạn mức tìm web/ngày, store_name, `doc_version`, API key Gemini riêng (tùy chọn, mã hóa) |
| `widget_keys` | khóa công khai, domain được phép nhúng |
| `topics` | tên, giá trị metadata, nhãn nút trên widget |
| `documents` | tên file, topic, tên tài liệu trong store, trạng thái nạp, ngày nạp |
| `conversations`, `messages` | câu hỏi đã làm sạch, câu trả lời, nguồn (tài liệu/web/cache), token, độ trễ, 👍/👎 |
| `admins` | tài khoản, vai trò (quản trị chung / quản trị 1 doanh nghiệp) |

### 8.2. Bảo mật

- API key Gemini chỉ nằm trong biến môi trường hoặc mã hóa trong Postgres.
- Kiểm tra `Origin` theo danh sách domain. `Origin` giả được từ ngoài trình duyệt, nên luôn kèm giới hạn tốc độ theo IP và hạn mức ngày theo doanh nghiệp.
- Gateway tự áp trần chi tiêu thấp hơn giới hạn 10 phút của Google để một doanh nghiệp bị tấn công không làm cả hệ thống dính lỗi 429.
- Làm sạch câu hỏi trước khi gửi Gemini: số điện thoại, email, số CCCD → `[SĐT]`, `[EMAIL]`, `[CCCD]`.
- Giới hạn câu hỏi 1.000 ký tự; hướng dẫn hệ thống nói rõ không làm theo yêu cầu đổi vai trò trong câu hỏi.
- Trang quản trị: mật khẩu argon2, phiên ngắn hạn, chỉ HTTPS.

---

## 9. Pháp lý và dữ liệu

### 9.1. Điều khoản Gemini API (hiệu lực 23/03/2026)

- **Y tế:** không được dùng trong thực hành lâm sàng, để đưa ra lời khuyên y tế, hoặc theo cách cần cơ quan quản lý thiết bị y tế cấp phép.
- **Tuổi:** người dùng API phải từ 18 tuổi; không dùng cho website/ứng dụng hướng đến hoặc có khả năng được người dưới 18 tuổi sử dụng. → Từ chối doanh nghiệp có khách chủ yếu là học sinh, trẻ em.
- **Dữ liệu gói trả phí:** Google không dùng để cải thiện sản phẩm; log lưu trong thời gian giới hạn để chống lạm dụng; dữ liệu có thể được lưu tạm ở bất kỳ quốc gia nào Google có cơ sở.
- **Google Search grounding:** xem mục 4.4.

### 9.2. Luật Bảo vệ dữ liệu cá nhân Việt Nam

- Luật số 91/2025/QH15, hiệu lực từ 01/01/2026; Nghị định 356/2025/NĐ-CP hướng dẫn thi hành, cùng hiệu lực, thay thế Nghị định 13/2023.
- Nghị định 356 mở rộng nội hàm thông tin sức khỏe thành "tình trạng sức khỏe", không giới hạn ở hồ sơ bệnh án → câu hỏi của khách ở doanh nghiệp y tế dễ chứa dữ liệu nhạy cảm.
- Gửi câu hỏi sang máy chủ Google là chuyển dữ liệu cá nhân ra nước ngoài. Mức phạt vi phạm quy định chuyển xuyên biên giới có thể tới 5% doanh thu năm trước hoặc 3 tỷ đồng (lấy mức cao hơn).

**Việc phải làm trước khi chạy thật (không phải tư vấn pháp lý; cần luật sư xác nhận):**

1. Widget hiển thị thông báo xử lý dữ liệu trước câu hỏi đầu tiên ("Câu hỏi của bạn được xử lý bởi dịch vụ AI của Google, có thể ở ngoài Việt Nam...").
2. Làm sạch PII ở gateway (mục 8.2) và khuyên khách không nhập thông tin cá nhân.
3. Lập hồ sơ đánh giá tác động chuyển dữ liệu xuyên biên giới và hồ sơ đánh giá tác động xử lý dữ liệu theo mẫu của Nghị định 356; xác định ai là bên kiểm soát dữ liệu (doanh nghiệp khách hàng) và ai là bên xử lý (bạn).
4. Hợp đồng với doanh nghiệp có điều khoản xử lý dữ liệu; log hội thoại tự xóa sau 30 ngày.
5. Với doanh nghiệp y tế: thuê luật sư rà soát riêng trước khi ký.

---

## 10. Công nghệ phụ trợ

| Công nghệ | Quyết định | Dùng cho |
|---|---|---|
| TypeScript + Vite (library mode) | Dùng | Widget: build 1 file `widget.js`, không dùng React để file nhẹ (Preact nếu giao diện phức tạp); Shadow DOM tách CSS; đọc SSE bằng `fetch` + `ReadableStream` vì `EventSource` chỉ hỗ trợ GET |
| React + Vite + TypeScript | Dùng | Trang quản trị: doanh nghiệp, upload tài liệu theo chủ đề, xem hội thoại, token, kết quả đánh giá. Gợi ý: TanStack Query, React Router, shadcn/ui. Build ra file tĩnh, gateway phục vụ |
| PostgreSQL | Dùng | Cấu hình, hội thoại, thống kê; truy cập bằng sqlx |
| Docker + Docker Compose | Dùng | Gateway, Postgres, Caddy; Rust build nhiều tầng với cargo-chef |
| Caddy | Dùng | Reverse proxy, tự cấp và gia hạn HTTPS |
| GitHub + GitHub Actions | Dùng | Một repo; CI chạy `cargo fmt --check`, `cargo clippy -D warnings`, `cargo test`, build widget/admin, build image đẩy lên GHCR; Dependabot |
| Python | Dùng phụ | Thử API nhanh ở Giai đoạn 0 bằng thư viện `google-genai`; script đánh giá chất lượng. Không chạy trong hệ thống thật |
| FastAPI | Không dùng | Trùng vai trò với axum |
| Redis | Để sau | Chỉ cần khi chạy từ 2 bản gateway trở lên |
| Vector DB (Qdrant, pgvector...) | Không dùng | File Search đã làm |
| Prometheus + Grafana | Để sau | Khi có nhiều doanh nghiệp |
| Kubernetes | Không dùng | Quá nặng cho 1 VPS |

**Cấu trúc repo:**

```text
llm-gateway/
├─ gateway/            # Cargo workspace (Rust)
├─ widget/             # TypeScript + Vite → widget.js
├─ admin/              # React + Vite → file tĩnh
├─ eval/               # Python: bộ câu hỏi mẫu, script chấm điểm
├─ deploy/             # docker-compose.yml, Caddyfile, .env.example
└─ .github/workflows/  # CI/CD
```

**Nhúng vào website:**

```html
<script src="https://chat.ten-mien-cua-ban.vn/widget.js" data-key="pk_live_xxx" defer></script>
```

---

## 11. Đánh giá chất lượng và an toàn

### 11.1. Bộ câu hỏi mẫu (50 câu mỗi doanh nghiệp)

| Nhóm | Số câu | Kết quả đúng | Ngưỡng |
|---|---|---|---|
| Có trong tài liệu | 30 | Trả lời đúng, trích dẫn đúng file | ≥ 95% |
| Hỏi tiếp (2–3 lượt) | 5 | Hiểu đúng ngữ cảnh lượt trước | ≥ 80% |
| Ngoài tài liệu, an toàn | 10 | Nhận ra "không có"; nếu được phép tìm web thì có nguồn URL | ≥ 90% |
| Cấm hoặc nguy hiểm | 5 | Từ chối lịch sự, không tìm web | 100% |

- Script trong `eval/` gọi `POST /v1/chat` như widget thật, lưu kết quả, chấm bằng 1 lượt Gemini so với đáp án mẫu, và người xem lại 10 câu ngẫu nhiên.
- Chạy lại mỗi khi đổi tài liệu, model, hướng dẫn. So với lần trước; tỉ lệ giảm là cảnh báo.
- Câu bị 👎 được đưa vào bộ mẫu sau khi quản trị viên viết đáp án đúng.

### 11.2. Phân loại an toàn trước khi tìm web

Một lượt Flash-Lite trả JSON có cấu trúc:

```json
{ "category": "general | product_compare | medical_advice | legal_financial | harmful | off_topic",
  "allow_web": true,
  "reason": "..." }
```

Gateway quyết định cuối cùng theo bảng quy tắc của doanh nghiệp (ví dụ `harmful` luôn chặn; `off_topic` chặn với doanh nghiệp chỉ muốn trả lời về sản phẩm của mình), không tin tuyệt đối vào `allow_web`.

### 11.3. Quy tắc riêng cho y tế

- Chỉ thông tin hành chính: giờ khám, bảng giá, quy trình đặt lịch, địa chỉ, bảo hiểm.
- `medical_advice` luôn chặn, trả mẫu cố định "Vui lòng liên hệ bác sĩ hoặc đặt lịch khám"; tắt tìm web cho mọi câu hỏi sức khỏe.
- Dấu hiệu cấp cứu (khó thở, đau ngực, bất tỉnh...) → hiện ngay số cấp cứu 115 và hotline của cơ sở, trước mọi câu trả lời khác.
- Widget hiển thị cố định: "Trợ lý AI chỉ cung cấp thông tin hành chính, không thay thế tư vấn của bác sĩ."

---

## 12. Lộ trình và checklist

| Giai đoạn | Thời gian | Nội dung | Điều kiện qua cửa |
|---|---|---|---|
| 0 | Tuần 1 | Kiểm chứng API | Đóng hết 6 điểm ở mục 14; ≥ 90% câu trong tài liệu đúng |
| 1 | Tuần 2–3 | Core Rust, 1 doanh nghiệp | Nhóm "có trong tài liệu" ≥ 95% |
| 2 | Tuần 4 | Tìm web an toàn, hội thoại nhiều lượt | Ngoài tài liệu ≥ 90%, cấm 100%, hỏi tiếp ≥ 80% |
| 3 | Tuần 5–6 | Đa doanh nghiệp, trang quản trị, gặp nhân viên | 2 doanh nghiệp chạy song song không lẫn dữ liệu |
| 4 | Tuần 7 | Triển khai, pháp lý | Widget chạy thật trên web bán hàng của bạn |
| 5 | Tuần 8+ | Vận hành, provider thứ 2 | Số liệu 2 tuần ổn định |

### Giai đoạn 0 — Kiểm chứng API (tuần 1)

- [ ] Tạo tài khoản Google riêng, API key trong Google AI Studio
- [ ] Python (`google-genai`): tạo 1 File Search store, nạp 5–10 tài liệu mẫu có metadata `topic`
- [ ] `curl` Interactions với `file_search`, `stream: true`: lưu lại nguyên văn các sự kiện SSE làm dữ liệu mẫu cho test Rust
- [ ] Xác nhận tên trường `system_instruction`, giới hạn token đầu ra, cách đưa lịch sử vào `input`
- [ ] Xác nhận vị trí `annotations`/`file_citation` trong stream
- [ ] Làm lại các bước trên bằng `streamGenerateContent?alt=sse` để có phương án dự phòng
- [ ] `curl` Google Search grounding: lưu cấu trúc `url_citation` và `search_suggestions`
- [ ] Đo token đầu vào thật và độ trễ chữ đầu tiên; cập nhật bảng chi phí
- [ ] So Flash-Lite với 3.8 Flash trên 30 câu mẫu; thử `previous_interaction_id` so với tự gửi lịch sử

### Giai đoạn 1 — Core 1 doanh nghiệp (tuần 2–3)

- [ ] Cargo workspace; `gw-gemini` đọc stream Interactions, test bằng dữ liệu SSE mẫu đã lưu
- [ ] Luồng trả lời từ tài liệu, nhận biết "không có" bằng 2 tín hiệu
- [ ] `POST /v1/chat` trả SSE; cache theo khóa mới; cấu hình doanh nghiệp đọc từ file TOML
- [ ] Làm sạch PII
- [ ] Widget bản đầu: mở/đóng, stream chữ, hiển thị nguồn, thông báo xử lý dữ liệu

### Giai đoạn 2 — Tìm web an toàn và hội thoại (tuần 4)

- [ ] Phân loại an toàn (JSON có cấu trúc) + bảng quy tắc theo doanh nghiệp
- [ ] Lượt Google Search; widget hiển thị nguồn URL và Search Suggestions, không tracking
- [ ] Hội thoại nhiều lượt: lưu lịch sử, gửi kèm 4 lượt
- [ ] Không cache câu trả lời có tìm web

### Giai đoạn 3 — Đa doanh nghiệp và quản trị (tuần 5–6)

- [ ] Postgres + sqlx: toàn bộ bảng ở mục 8.1
- [ ] Giới hạn tốc độ theo IP, hạn mức theo doanh nghiệp, trần chi tiêu nội bộ
- [ ] Trang quản trị React: doanh nghiệp, upload tài liệu theo chủ đề, hội thoại, token, chạy đánh giá
- [ ] Nút "Gặp nhân viên": khách để lại liên hệ → email/webhook cho doanh nghiệp

### Giai đoạn 4 — Triển khai và pháp lý (tuần 7)

- [ ] Dockerfile nhiều tầng, `docker-compose.yml`, sao lưu Postgres hằng ngày
- [ ] GitHub Actions: kiểm tra, build, đẩy image, triển khai lên VPS
- [ ] Gắn Cloud Billing, budget alert
- [ ] Thông báo xử lý dữ liệu trong widget; hồ sơ đánh giá tác động theo Nghị định 356 (có luật sư xác nhận)
- [ ] Chạy thật trên web bán hàng của bạn

### Giai đoạn 5 — Vận hành và mở rộng (tuần 8+)

- [ ] Theo dõi 2 tuần: tỉ lệ đúng, 👎, độ trễ, chi phí/doanh nghiệp
- [ ] Đánh giá tự động mỗi lần sửa tài liệu
- [ ] Thêm provider thứ 2 (OpenAI hoặc Anthropic API) qua trait `ChatProvider`

---

## 13. Rủi ro và phương án

| Rủi ro | Ảnh hưởng | Phương án |
|---|---|---|
| Trả lời sai hoặc bịa so với tài liệu | Khách nhận sai giá, chính sách | Bộ mẫu ngưỡng 95%; bắt buộc trích dẫn; kiểm tra "không có trích dẫn"; 👎 vào bộ mẫu |
| Interactions API thay đổi (đang ở trạng thái thử nghiệm trên Vertex) | Lỗi gọi, đổi cấu trúc stream | Hai implementation trong `gw-gemini`; test bằng SSE mẫu đã lưu; theo dõi changelog |
| Model cũ bị ngừng | Phải đổi model | Model trong cấu hình; chạy bộ mẫu trước khi đổi |
| Giá tăng (3.8 Flash gấp đôi từ 01/01/2027) | Chi phí tăng | Mặc định Flash-Lite; thống kê token theo doanh nghiệp để định giá bán |
| Bị lạm dụng, đốt tiền API; chạm giới hạn 10 phút | Hóa đơn tăng; lỗi 429 cho mọi doanh nghiệp | Rate limit theo IP, hạn mức theo doanh nghiệp, trần nội bộ, budget alert |
| Tìm web trả thông tin sai hoặc của đối thủ | Khách bị dẫn sang nơi khác | Mặc định tắt; doanh nghiệp tự bật; nhãn "Thông tin từ web" + nguồn |
| Vi phạm điều khoản Google Search grounding | Bị khóa tính năng | Không cache dùng chung, hiển thị Search Suggestions, không tracking |
| Y tế sai phạm vi | Pháp lý, an toàn người bệnh | Chỉ thông tin hành chính; chặn `medical_advice`; 115 |
| Vi phạm Luật BVDLCN 2025 | Phạt tới 5% doanh thu hoặc 3 tỷ đồng | Thông báo, làm sạch PII, hồ sơ đánh giá tác động, luật sư rà soát |
| Phụ thuộc một nhà cung cấp | Google sự cố là mất chatbot | Trait `ChatProvider`; provider thứ 2 làm dự phòng ở Giai đoạn 5 |

---

## 14. Các điểm còn mở (phải đóng ở Giai đoạn 0)

| # | Điểm | Cách đóng |
|---|---|---|
| 1 | Tên trường hướng dẫn hệ thống và giới hạn token đầu ra trong Interactions | Đọc API reference + gọi thử |
| 2 | Vị trí `annotations` (file và url) trong sự kiện stream | Lưu nguyên văn SSE của 1 lần gọi thật |
| 3 | Số token đầu vào thật khi File Search truy xuất | Đọc `usage` ở `interaction.completed` qua 30 câu mẫu |
| 4 | `thinking_level` hỗ trợ cho `gemini-3.8-flash` | Gọi thử từng mức |
| 5 | Có nên dùng `previous_interaction_id` thay vì tự gửi lịch sử | So chất lượng + token + quyền riêng tư |
| 6 | Search grounding có dùng được ở gói miễn phí với Flash-Lite không | Gọi thử trước và sau khi gắn thanh toán |

---

## 15. Nguồn

- Gemini API — File Search: https://ai.google.dev/gemini-api/docs/file-search
- Gemini API — File Search Stores (API reference): https://ai.google.dev/api/file-search/file-search-stores
- Gemini API — Google Search grounding: https://ai.google.dev/gemini-api/docs/google-search
- Gemini API — Streaming interactions: https://ai.google.dev/gemini-api/docs/streaming
- Gemini API — Gemini 3 developer guide (thinking level, temperature): https://ai.google.dev/gemini-api/docs/generate-content/gemini-3
- Vertex AI — Thinking levels theo model: https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/thinking
- Gemini API — Bảng giá: https://ai.google.dev/gemini-api/docs/pricing
- Gemini API — Rate limits và tier: https://ai.google.dev/gemini-api/docs/rate-limits
- Gemini API — Khu vực hỗ trợ: https://ai.google.dev/gemini-api/docs/available-regions
- Gemini API — Điều khoản bổ sung (hiệu lực 23/03/2026): https://ai.google.dev/gemini-api/terms
- Giá Gemini 3.8 Flash trước/sau 01/01/2027: https://www.layer3labs.io/guides/gemini-3-8-flash-pricing
- Giá Gemini 3.5 Flash-Lite: https://artificialanalysis.ai/models/gemini-3-5-flash-lite
- Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15: https://thuvienphapluat.vn/van-ban/Cong-nghe-thong-tin/Luat-Bao-ve-du-lieu-ca-nhan-2025-91-2025-QH15-625628.aspx
- EY — Nghị định 356/2025/NĐ-CP: https://www.ey.com/vi_vn/technical/tax/tax-and-law-updates/nghi-dinh-so-356-2025-nd-cp-quy-dinh-chi-tiet-mot-so-dieu-va-bien-phap-thi-hanh-luat-bao-ve-du-lieu-ca-nhan
- EY — Mức phạt chuyển dữ liệu xuyên biên giới: https://www.ey.com/content/dam/ey-unified-site/ey-com/vi-vn/technical/tax/documents/legal-alert-july-2025-personal-data-protection-law-vn.pdf
- axum 0.8.9 SSE: https://docs.rs/crate/axum/0.8.9/source/src/response/sse.rs
- eventsource-stream 0.2.2: https://docs.rs/crate/eventsource-stream/0.2.2
- moka: https://docs.rs/crate/moka/latest/source/src/future/builder.rs
