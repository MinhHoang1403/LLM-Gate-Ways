//! Nạp cấu hình cho lõi.
//!
//! Việc của file này:
//! - đọc `config.toml` (cổng, model, mức suy luận, bật/tắt tìm web, từ khóa cấm, câu chữ hiển thị);
//! - đọc khóa bí mật từ biến môi trường (GEMINI_API_KEY, FILE_SEARCH_STORES);
//! - đọc nội dung các file trong `prompts/` và thay `{assistant_name}`.
//!
//! Mọi phần khác của lõi lấy cấu hình qua đây, không tự đọc file.

use std::path::{Path, PathBuf};

use serde::Deserialize;

/// Lỗi khi nạp cấu hình: dừng khởi động và in rõ thiếu gì.
#[derive(Debug, thiserror::Error)]
pub enum ConfigError {
    #[error("không đọc được {path}: {source}")]
    Read {
        path: PathBuf,
        source: std::io::Error,
    },
    #[error("config.toml sai định dạng: {0}")]
    Parse(#[from] toml::de::Error),
    #[error("thiếu biến môi trường {0} (điền trong file .env ở thư mục gốc)")]
    MissingEnv(&'static str),
    #[error("config.toml không hợp lệ: {0}")]
    Invalid(String),
}

#[derive(Debug, Clone, Deserialize)]
pub struct ServerConfig {
    pub port: u16,
    pub gemini_timeout_secs: u64,
}

#[derive(Debug, Clone, Deserialize)]
pub struct GeminiConfig {
    pub interactions_url: String,
    /// Số lần tự thử lại khi Gemini báo quá tải (503).
    pub retry_attempts: u32,
    /// Thời gian chờ trước lần thử lại đầu, nhân đôi ở mỗi lần sau.
    pub retry_base_delay_ms: u64,
}

#[derive(Debug, Clone, Deserialize)]
struct AssistantConfig {
    name: String,
}

#[derive(Debug, Clone, Deserialize)]
struct PromptPaths {
    docs: PathBuf,
    web: PathBuf,
    chat: PathBuf,
}

#[derive(Debug, Clone, Deserialize)]
pub struct AnswerConfig {
    pub web_fallback: bool,
    pub default_model: String,
    pub default_thinking_level: String,
    pub max_output_tokens: u32,
    pub max_message_chars: usize,
    pub blocked_keywords: Vec<String>,
}

/// Câu chữ hiển thị cho người dùng, sửa trong `config.toml` mục `[messages]`.
#[derive(Debug, Clone, Deserialize)]
pub struct Messages {
    pub status_docs: String,
    pub status_web: String,
    pub not_found: String,
    pub blocked: String,
    pub rate_limited: String,
    pub web_search_quota: String,
    pub model_quota: String,
    pub overloaded: String,
    pub timeout: String,
    pub upstream: String,
    pub bad_request: String,
    pub no_store: String,
}

#[derive(Debug, Clone, Deserialize)]
pub struct ModelConfig {
    pub id: String,
    pub label: String,
    pub thinking_levels: Vec<String>,
}

/// Đúng cấu trúc file `config.toml`.
#[derive(Debug, Deserialize)]
struct FileConfig {
    server: ServerConfig,
    gemini: GeminiConfig,
    assistant: AssistantConfig,
    prompts: PromptPaths,
    answer: AnswerConfig,
    messages: Messages,
    models: Vec<ModelConfig>,
}

/// Nội dung hướng dẫn hệ thống cho từng chế độ, đã thay `{assistant_name}`.
#[derive(Debug, Clone)]
pub struct Prompts {
    pub docs: String,
    pub web: String,
    pub chat: String,
}

/// Cấu hình đầy đủ mà lõi dùng khi chạy.
#[derive(Debug, Clone)]
pub struct Config {
    pub server: ServerConfig,
    pub gemini: GeminiConfig,
    pub answer: AnswerConfig,
    pub messages: Messages,
    pub models: Vec<ModelConfig>,
    pub prompts: Prompts,
    pub gemini_api_key: String,
    /// Các kho tài liệu dạng `fileSearchStores/...`; chế độ Tài liệu tìm trong tất cả.
    /// Danh sách trống thì chế độ Tài liệu báo lỗi rõ ràng.
    pub file_search_stores: Vec<String>,
}

impl Config {
    /// Tìm model trong danh sách cho phép.
    pub fn model(&self, id: &str) -> Option<&ModelConfig> {
        self.models.iter().find(|m| m.id == id)
    }
}

/// Nạp cấu hình từ thư mục `dir` (chứa `config.toml` và `prompts/`) và từ biến môi trường.
pub fn load(dir: &Path) -> Result<Config, ConfigError> {
    let api_key = env_value("GEMINI_API_KEY").ok_or(ConfigError::MissingEnv("GEMINI_API_KEY"))?;
    let stores = parse_store_list(&env_value("FILE_SEARCH_STORES").unwrap_or_default());
    load_with(dir, api_key, stores)
}

/// Tách danh sách kho viết cách nhau bằng dấu phẩy, bỏ khoảng trắng, dòng trống và kho trùng.
pub fn parse_store_list(raw: &str) -> Vec<String> {
    let mut stores: Vec<String> = Vec::new();
    for name in raw.split(',').map(str::trim).filter(|s| !s.is_empty()) {
        if !stores.iter().any(|s| s == name) {
            stores.push(name.to_string());
        }
    }
    stores
}

/// Phần nạp không phụ thuộc biến môi trường, để test gọi trực tiếp.
pub fn load_with(
    dir: &Path,
    gemini_api_key: String,
    file_search_stores: Vec<String>,
) -> Result<Config, ConfigError> {
    let raw = read_file(&dir.join("config.toml"))?;
    let file: FileConfig = toml::from_str(&raw)?;
    validate(&file)?;

    let name = &file.assistant.name;
    let prompt = |rel: &Path| -> Result<String, ConfigError> {
        Ok(read_file(&dir.join(rel))?.replace("{assistant_name}", name))
    };
    let prompts = Prompts {
        docs: prompt(&file.prompts.docs)?,
        web: prompt(&file.prompts.web)?,
        chat: prompt(&file.prompts.chat)?,
    };

    Ok(Config {
        server: file.server,
        gemini: file.gemini,
        answer: file.answer,
        messages: file.messages,
        models: file.models,
        prompts,
        gemini_api_key,
        file_search_stores,
    })
}

/// Bắt lỗi cấu hình ngay lúc khởi động, thay vì để người dùng gặp khi đang chat.
fn validate(file: &FileConfig) -> Result<(), ConfigError> {
    let default = file
        .models
        .iter()
        .find(|m| m.id == file.answer.default_model)
        .ok_or_else(|| {
            ConfigError::Invalid(format!(
                "default_model \"{}\" không có trong [[models]]",
                file.answer.default_model
            ))
        })?;
    if let Some(m) = file.models.iter().find(|m| m.thinking_levels.is_empty()) {
        return Err(ConfigError::Invalid(format!(
            "model \"{}\" chưa khai báo thinking_levels",
            m.id
        )));
    }
    if !default
        .thinking_levels
        .contains(&file.answer.default_thinking_level)
    {
        return Err(ConfigError::Invalid(format!(
            "default_thinking_level \"{}\" không có trong thinking_levels của model mặc định",
            file.answer.default_thinking_level
        )));
    }
    Ok(())
}

/// Đọc biến môi trường; chuỗi rỗng coi như chưa đặt.
fn env_value(key: &str) -> Option<String> {
    std::env::var(key)
        .ok()
        .map(|v| v.trim().to_string())
        .filter(|v| !v.is_empty())
}

fn read_file(path: &Path) -> Result<String, ConfigError> {
    std::fs::read_to_string(path).map_err(|source| ConfigError::Read {
        path: path.to_path_buf(),
        source,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Thư mục `core/`, nơi có `config.toml` thật của dự án.
    fn core_dir() -> &'static Path {
        Path::new(env!("CARGO_MANIFEST_DIR"))
    }

    #[test]
    fn loads_project_config() {
        let cfg = load_with(core_dir(), "key".into(), Vec::new()).expect("config.toml hợp lệ");
        assert!(cfg.model(&cfg.answer.default_model).is_some());
        assert!(!cfg.prompts.docs.contains("{assistant_name}"));
        assert!(cfg.prompts.docs.contains("[[KHONG_CO]]"));
    }

    #[test]
    fn store_list_trims_and_dedupes() {
        assert_eq!(
            parse_store_list(" fileSearchStores/a, fileSearchStores/b ,,fileSearchStores/a "),
            ["fileSearchStores/a", "fileSearchStores/b"]
        );
        assert!(parse_store_list("  ").is_empty());
    }
}
