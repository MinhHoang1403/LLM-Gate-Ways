//! Trait chung cho mọi nhà cung cấp LLM (provider).
//!
//! Việc của file này: định nghĩa `ChatProvider` với hai cách gọi
//! - `complete`: chờ trọn câu trả lời kèm trích dẫn (dùng cho chế độ docs và tìm web);
//! - `stream`: nhận câu trả lời từng đoạn (dùng cho chat tự do);
//!
//! File này cũng định nghĩa các kiểu `ChatRequest`, `ChatResult`, `ChatEvent`, `Usage`.
//! Thêm OpenAI hay Claude về sau = viết thêm một struct cài trait này. Theo docs/ke-hoach-llm-gateway.md mục 7.5.

use futures_util::stream::BoxStream;

/// Ai nói lượt này trong lịch sử hội thoại.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Role {
    User,
    Model,
}

/// Một lượt trong lịch sử hội thoại (chỉ phần chữ).
#[derive(Debug, Clone)]
pub struct Turn {
    pub role: Role,
    pub text: String,
}

/// Công cụ gắn kèm lời gọi. Gemini không cho dùng chung File Search và Google Search trong một lần gọi.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Tool {
    None,
    /// Tìm trong tất cả các kho cùng lúc: Gemini tự chọn đoạn liên quan ở bất kỳ kho nào
    /// (gọi thật 16/12/2026: trích đúng file ở đúng kho).
    FileSearch {
        stores: Vec<String>,
    },
    GoogleSearch,
}

#[derive(Debug, Clone)]
pub struct ChatRequest {
    pub model: String,
    pub thinking_level: String,
    pub system_instruction: String,
    pub history: Vec<Turn>,
    pub message: String,
    pub tool: Tool,
    pub max_output_tokens: u32,
}

/// Một file tài liệu được trích dẫn.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FileCitation {
    pub name: String,
    pub page: Option<u32>,
}

/// Một trang web được trích dẫn.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct WebCitation {
    pub url: String,
    pub title: String,
}

/// Số token của một lời gọi.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct Usage {
    pub input: u64,
    pub output: u64,
    pub thought: u64,
}

impl Usage {
    /// Cộng dồn khi một câu trả lời cần hai lời gọi (tài liệu rồi tìm web).
    pub fn add(self, other: Usage) -> Usage {
        Usage {
            input: self.input + other.input,
            output: self.output + other.output,
            thought: self.thought + other.thought,
        }
    }
}

/// Kết quả trọn vẹn của `complete`.
#[derive(Debug, Clone, Default)]
pub struct ChatResult {
    pub text: String,
    pub files: Vec<FileCitation>,
    pub links: Vec<WebCitation>,
    /// HTML "Search Suggestions" Google bắt buộc hiển thị khi dùng Google Search.
    pub search_suggestions: Option<String>,
    pub usage: Usage,
}

/// Một sự kiện của `stream`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ChatEvent {
    Text(String),
    Usage(Usage),
}

/// Lỗi từ provider, đã phân loại để báo người dùng (docs/ke-hoach-llm-gateway.md mục 7.4).
#[derive(Debug, Clone, thiserror::Error, PartialEq, Eq)]
pub enum ProviderError {
    /// HTTP 429: hết hạn mức hoặc gói miễn phí không có hạn mức cho model/tính năng.
    /// Giữ nguyên văn lỗi của Google để answer.rs phân loại (hạn mức 0, Tìm web, quá số lượt).
    #[error("hết hạn mức: {0}")]
    RateLimited(String),
    /// HTTP 503: model quá tải phía Google, thường chỉ tạm thời.
    #[error("model quá tải: {0}")]
    Overloaded(String),
    /// Quá thời gian chờ cấu hình ở `gemini_timeout_secs`.
    #[error("hết thời gian chờ")]
    Timeout,
    /// HTTP 400: tên trường hoặc giá trị sai.
    #[error("yêu cầu bị từ chối: {0}")]
    BadRequest(String),
    /// HTTP 5xx, lỗi mạng, hoặc lỗi giữa stream.
    #[error("lỗi từ nhà cung cấp: {0}")]
    Upstream(String),
}

pub type ChatStream = BoxStream<'static, Result<ChatEvent, ProviderError>>;

#[async_trait::async_trait]
pub trait ChatProvider: Send + Sync {
    /// Chờ trọn câu, có trích dẫn: dùng cho docs và tìm web.
    async fn complete(&self, req: ChatRequest) -> Result<ChatResult, ProviderError>;
    /// Từng đoạn: dùng cho chat tự do.
    async fn stream(&self, req: ChatRequest) -> Result<ChatStream, ProviderError>;
}
