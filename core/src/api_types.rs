//! Kiểu dữ liệu giữa khối api (FastAPI) và lõi Rust.
//!
//! Việc của file này: định nghĩa request `POST /answer`, các sự kiện SSE
//! (status, text, sources, usage, done, error) và response `GET /models`.
//! Định dạng theo docs/ke-hoach-llm-gateway.md mục 7.3. Đây là "hợp đồng" với khối api:
//! đổi ở đây thì `api/app/schemas.py` và `api/app/services/core_client.py` phải đổi theo.

use serde::{Deserialize, Serialize};

/// Chế độ hỏi: theo tài liệu hoặc chat tự do.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Mode {
    Docs,
    Chat,
}

impl Mode {
    pub fn as_str(self) -> &'static str {
        match self {
            Mode::Docs => "docs",
            Mode::Chat => "chat",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum HistoryRole {
    User,
    Model,
}

#[derive(Debug, Clone, Deserialize)]
pub struct HistoryTurn {
    pub role: HistoryRole,
    pub text: String,
}

/// Request `POST /answer`.
#[derive(Debug, Clone, Deserialize)]
pub struct AnswerRequest {
    pub mode: Mode,
    pub message: String,
    #[serde(default)]
    pub history: Vec<HistoryTurn>,
    /// Trống thì dùng `default_model` trong config.toml.
    #[serde(default)]
    pub model: Option<String>,
    /// Trống thì dùng mức mặc định (hoặc mức đầu tiên model hỗ trợ).
    #[serde(default)]
    pub thinking_level: Option<String>,
    /// Các kho tài liệu (`fileSearchStores/...`) để tìm ở chế độ docs. Khối api gửi các kho
    /// đang bật trong bảng `stores`, nên tạo hay tắt kho trên giao diện có hiệu lực ngay,
    /// không phải sửa cấu hình hay khởi động lại lõi.
    #[serde(default)]
    pub stores: Vec<String>,
    /// Mặc định bật (rules.md 3.1).
    #[serde(default = "default_true")]
    pub web_search: bool,
}

fn default_true() -> bool {
    true
}

/// Câu trả lời lấy từ đâu.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Source {
    Docs,
    Web,
    Chat,
    None,
    Clarify,
    Blocked,
}

impl Source {
    pub fn as_str(self) -> &'static str {
        match self {
            Source::Docs => "docs",
            Source::Web => "web",
            Source::Chat => "chat",
            Source::None => "none",
            Source::Clarify => "clarify",
            Source::Blocked => "blocked",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct FileRef {
    pub name: String,
    pub page: Option<u32>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct LinkRef {
    pub url: String,
    pub title: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct TextData {
    pub text: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct SourcesData {
    pub source: Source,
    pub files: Vec<FileRef>,
    pub links: Vec<LinkRef>,
    pub search_suggestions: Option<String>,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct UsageData {
    pub input: u64,
    pub output: u64,
    pub thought: u64,
    pub model: String,
    pub thinking_level: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct DoneData {
    pub latency_ms: u64,
}

/// Mã lỗi gửi cho khối api.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum ErrorCode {
    RateLimited,
    /// 429 khi dùng Google Search: gói hiện tại không có hạn mức cho Tìm web.
    WebSearchQuota,
    /// 429 vì model có hạn mức 0 ở gói hiện tại.
    ModelQuota,
    /// 503: model quá tải, đã tự thử lại.
    Overloaded,
    Timeout,
    Upstream,
    Invalid,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct ErrorData {
    pub code: ErrorCode,
    pub message: String,
}

/// Một sự kiện SSE gửi cho khối api. Tên sự kiện ở `name()`, dữ liệu JSON ở `data_json()`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum CoreEvent {
    Status(TextData),
    Text(TextData),
    Sources(SourcesData),
    Usage(UsageData),
    Done(DoneData),
    Error(ErrorData),
}

impl CoreEvent {
    pub fn name(&self) -> &'static str {
        match self {
            CoreEvent::Status(_) => "status",
            CoreEvent::Text(_) => "text",
            CoreEvent::Sources(_) => "sources",
            CoreEvent::Usage(_) => "usage",
            CoreEvent::Done(_) => "done",
            CoreEvent::Error(_) => "error",
        }
    }

    pub fn data_json(&self) -> String {
        let value = match self {
            CoreEvent::Status(d) | CoreEvent::Text(d) => serde_json::to_string(d),
            CoreEvent::Sources(d) => serde_json::to_string(d),
            CoreEvent::Usage(d) => serde_json::to_string(d),
            CoreEvent::Done(d) => serde_json::to_string(d),
            CoreEvent::Error(d) => serde_json::to_string(d),
        };
        // Các kiểu trên chỉ có chuỗi và số nên không thể lỗi khi chuyển sang JSON.
        value.expect("kiểu sự kiện luôn chuyển được sang JSON")
    }
}

/// Một model trong response `GET /models`.
#[derive(Debug, Clone, Serialize)]
pub struct ModelInfo {
    pub id: String,
    pub label: String,
    pub thinking_levels: Vec<String>,
}

/// Response `GET /models`.
#[derive(Debug, Clone, Serialize)]
pub struct ModelsResponse {
    pub default_model: String,
    pub default_thinking_level: String,
    pub models: Vec<ModelInfo>,
}
