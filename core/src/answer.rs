//! Luồng trả lời một tin nhắn.
//!
//! Việc của file này (sơ đồ ở docs/ke-hoach-llm-gateway.md mục 7.4):
//! 1. kiểm tra độ dài, model, mức suy luận, chế độ, từ khóa cấm;
//! 2. chế độ docs: hỏi Gemini kèm File Search; nếu không có trích dẫn file
//!    hoặc có chuỗi [[KHONG_CO]] thì chuyển sang tìm web hoặc trả lời xin lỗi;
//! 3. chế độ chat: chuyển thẳng sang Gemini, trả lời từng đoạn
//!    (bật tìm web thì chờ trọn câu để lấy được nguồn);
//! 4. phát các sự kiện SSE: status, text, sources, usage, done, error.
//!
//! Lõi không lưu gì: lịch sử hội thoại do khối api gửi kèm trong từng yêu cầu.

use std::sync::Arc;
use std::time::Instant;

use futures_util::StreamExt;
use futures_util::stream::BoxStream;

use crate::api_types::{
    AnswerRequest, CoreEvent, DoneData, ErrorCode, ErrorData, FileRef, HistoryRole, LinkRef, Mode,
    Source, SourcesData, TextData, UsageData,
};
use crate::config::{Config, Messages};
use crate::provider::{
    ChatEvent, ChatProvider, ChatRequest, ChatResult, ProviderError, Role, Tool, Turn, Usage,
};

/// Chuỗi model trả khi tài liệu không có thông tin; quy ước trong `prompts/docs.md`.
const NOT_FOUND_MARKER: &str = "[[KHONG_CO]]";
/// Chuỗi đứng đầu câu hỏi lại khi câu hỏi mơ hồ; quy ước trong `prompts/docs.md`.
const CLARIFY_MARKER: &str = "[[HOI_LAI]]";

/// Yêu cầu đã kiểm tra hợp lệ, model và mức suy luận đã chốt.
#[derive(Debug, Clone)]
pub struct ValidRequest {
    pub mode: Mode,
    pub message: String,
    pub history: Vec<Turn>,
    pub model: String,
    pub thinking_level: String,
    pub web_search: bool,
}

/// Kiểm tra request trước khi mở SSE; lỗi thì khối api nhận HTTP 400 với `{code, message}`.
pub fn validate(cfg: &Config, req: AnswerRequest) -> Result<ValidRequest, ErrorData> {
    let invalid = |message: String| ErrorData {
        code: ErrorCode::Invalid,
        message,
    };
    let message = req.message.trim().to_string();
    if message.is_empty() {
        return Err(invalid("Tin nhắn trống.".into()));
    }
    let max = cfg.answer.max_message_chars;
    if message.chars().count() > max {
        return Err(invalid(format!("Tin nhắn dài quá {max} ký tự.")));
    }
    if req.mode == Mode::Docs && cfg.file_search_stores.is_empty() {
        return Err(invalid(cfg.messages.no_store.clone()));
    }

    let model_id = req
        .model
        .unwrap_or_else(|| cfg.answer.default_model.clone());
    let model = cfg
        .model(&model_id)
        .ok_or_else(|| invalid(format!("Model \"{model_id}\" không có trong danh sách.")))?;
    // Không gửi mức suy luận thì dùng mức mặc định nếu model hỗ trợ, không thì mức đầu tiên của model.
    let level = match req.thinking_level {
        Some(level) => level,
        None if model
            .thinking_levels
            .contains(&cfg.answer.default_thinking_level) =>
        {
            cfg.answer.default_thinking_level.clone()
        }
        None => model.thinking_levels[0].clone(),
    };
    if !model.thinking_levels.contains(&level) {
        return Err(invalid(format!(
            "Model \"{model_id}\" không hỗ trợ mức suy luận \"{level}\"."
        )));
    }

    let history = req
        .history
        .into_iter()
        .map(|t| Turn {
            role: match t.role {
                HistoryRole::User => Role::User,
                HistoryRole::Model => Role::Model,
            },
            text: t.text,
        })
        .collect();
    Ok(ValidRequest {
        mode: req.mode,
        message,
        history,
        model: model_id,
        thinking_level: level,
        web_search: req.web_search,
    })
}

/// Kết quả xét câu trả lời chế độ docs.
#[derive(Debug, PartialEq, Eq)]
enum DocsVerdict {
    /// Câu hỏi mơ hồ, model hỏi lại (đã bỏ chuỗi đánh dấu).
    Clarify(String),
    /// Có trong tài liệu: có trích dẫn file và không có chuỗi "không có".
    Found,
    /// Không có trong tài liệu: không đưa câu trả lời của model ra (kế hoạch mục 4.2).
    NotFound,
}

fn judge_docs(result: &ChatResult) -> DocsVerdict {
    let text = result.text.trim();
    if let Some(rest) = text.strip_prefix(CLARIFY_MARKER) {
        return DocsVerdict::Clarify(rest.trim().to_string());
    }
    if result.files.is_empty() || text.contains(NOT_FOUND_MARKER) || text.is_empty() {
        return DocsVerdict::NotFound;
    }
    DocsVerdict::Found
}

/// Có chứa từ khóa cấm không (so không phân biệt hoa thường).
fn is_blocked(cfg: &Config, message: &str) -> bool {
    let lower = message.to_lowercase();
    cfg.answer
        .blocked_keywords
        .iter()
        .any(|k| lower.contains(&k.to_lowercase()))
}

/// Chuỗi Google ghi trong lỗi 429 khi model không có lượt nào ở gói hiện tại
/// (nguyên văn ở `tests/fixtures/model-quota-error.json`).
const ZERO_QUOTA_MARKER: &str = "limit: 0";

/// Đổi lỗi provider thành sự kiện `error` với câu thông báo trong config.toml.
///
/// Lỗi 429 tách 3 trường hợp để người dùng biết đúng việc phải làm. Cùng model, cùng câu hỏi,
/// tắt Tìm web thì chạy, bật thì 429 (gọi thật 16/12/2026): nên 429 của lời gọi có Google Search
/// là do Tìm web, không phải model hết lượt, dù AI Studio vẫn báo model còn hạn mức.
fn error_data(messages: &Messages, err: &ProviderError, used_web: bool, model: &str) -> ErrorData {
    let (code, template) = match err {
        ProviderError::RateLimited(body) if body.contains(ZERO_QUOTA_MARKER) => {
            (ErrorCode::ModelQuota, &messages.model_quota)
        }
        ProviderError::RateLimited(_) if used_web => {
            (ErrorCode::WebSearchQuota, &messages.web_search_quota)
        }
        ProviderError::RateLimited(_) => (ErrorCode::RateLimited, &messages.rate_limited),
        ProviderError::Overloaded(_) => (ErrorCode::Overloaded, &messages.overloaded),
        ProviderError::Timeout => (ErrorCode::Timeout, &messages.timeout),
        ProviderError::BadRequest(_) => (ErrorCode::Upstream, &messages.bad_request),
        ProviderError::Upstream(_) => (ErrorCode::Upstream, &messages.upstream),
    };
    ErrorData {
        code,
        message: template.replace("{model}", model),
    }
}

fn text_event(text: impl Into<String>) -> CoreEvent {
    CoreEvent::Text(TextData { text: text.into() })
}

fn status_event(text: &str) -> CoreEvent {
    CoreEvent::Status(TextData {
        text: text.to_string(),
    })
}

fn sources_event(source: Source, result: Option<&ChatResult>) -> CoreEvent {
    let (files, links, search_suggestions) = match result {
        Some(r) => (
            r.files
                .iter()
                .map(|f| FileRef {
                    name: f.name.clone(),
                    page: f.page,
                })
                .collect(),
            r.links
                .iter()
                .map(|l| LinkRef {
                    url: l.url.clone(),
                    title: l.title.clone(),
                })
                .collect(),
            r.search_suggestions.clone(),
        ),
        None => (Vec::new(), Vec::new(), None),
    };
    CoreEvent::Sources(SourcesData {
        source,
        files,
        links,
        search_suggestions,
    })
}

/// Chạy luồng trả lời, trả chuỗi sự kiện SSE. Khối api đóng kết nối thì chuỗi bị hủy,
/// lời gọi Gemini đang chạy cũng dừng theo.
pub fn run(
    cfg: Arc<Config>,
    provider: Arc<dyn ChatProvider>,
    req: ValidRequest,
) -> BoxStream<'static, CoreEvent> {
    Box::pin(async_stream::stream! {
        let started = Instant::now();
        let chat_request = |system: &str, tool: Tool| ChatRequest {
            model: req.model.clone(),
            thinking_level: req.thinking_level.clone(),
            system_instruction: system.to_string(),
            history: req.history.clone(),
            message: req.message.clone(),
            tool,
            max_output_tokens: cfg.answer.max_output_tokens,
        };
        let mut usage = Usage::default();
        let source: Source;
        let mut file_count = 0;

        // Bị chặn: không gọi Gemini, không tìm web.
        if is_blocked(&cfg, &req.message) {
            source = Source::Blocked;
            yield text_event(&cfg.messages.blocked);
            yield sources_event(source, None);
        } else if req.mode == Mode::Chat && !req.web_search {
            // Chat tự do: chuyển từng đoạn chữ ngay khi Gemini gửi về.
            source = Source::Chat;
            let mut stream = match provider.stream(chat_request(&cfg.prompts.chat, Tool::None)).await {
                Ok(s) => s,
                Err(e) => { yield CoreEvent::Error(error_data(&cfg.messages, &e, false, &req.model)); return; }
            };
            while let Some(item) = stream.next().await {
                match item {
                    Ok(ChatEvent::Text(t)) => yield text_event(t),
                    Ok(ChatEvent::Usage(u)) => usage = u,
                    Err(e) => { yield CoreEvent::Error(error_data(&cfg.messages, &e, false, &req.model)); return; }
                }
            }
            yield sources_event(source, None);
        } else if req.mode == Mode::Chat {
            // Chat tự do có tìm web: chờ trọn câu để có link và Search Suggestions.
            source = Source::Web;
            yield status_event(&cfg.messages.status_web);
            match provider.complete(chat_request(&cfg.prompts.chat, Tool::GoogleSearch)).await {
                Ok(r) => {
                    usage = r.usage;
                    yield text_event(r.text.clone());
                    yield sources_event(source, Some(&r));
                }
                Err(e) => { yield CoreEvent::Error(error_data(&cfg.messages, &e, true, &req.model)); return; }
            }
        } else {
            // Chế độ docs: tìm trong tất cả các kho. `validate` đã bảo đảm có ít nhất một kho.
            let stores = cfg.file_search_stores.clone();
            yield status_event(&cfg.messages.status_docs);
            let docs = match provider.complete(chat_request(&cfg.prompts.docs, Tool::FileSearch { stores })).await {
                Ok(r) => r,
                Err(e) => { yield CoreEvent::Error(error_data(&cfg.messages, &e, false, &req.model)); return; }
            };
            usage = docs.usage;
            match judge_docs(&docs) {
                DocsVerdict::Clarify(question) => {
                    source = Source::Clarify;
                    yield text_event(question);
                    yield sources_event(source, None);
                }
                DocsVerdict::Found => {
                    source = Source::Docs;
                    file_count = docs.files.len();
                    yield text_event(docs.text.trim().to_string());
                    yield sources_event(source, Some(&docs));
                }
                DocsVerdict::NotFound if cfg.answer.web_fallback && req.web_search => {
                    source = Source::Web;
                    yield status_event(&cfg.messages.status_web);
                    match provider.complete(chat_request(&cfg.prompts.web, Tool::GoogleSearch)).await {
                        Ok(r) => {
                            usage = usage.add(r.usage);
                            yield text_event(r.text.clone());
                            yield sources_event(source, Some(&r));
                        }
                        Err(e) => { yield CoreEvent::Error(error_data(&cfg.messages, &e, true, &req.model)); return; }
                    }
                }
                DocsVerdict::NotFound => {
                    source = Source::None;
                    yield text_event(&cfg.messages.not_found);
                    yield sources_event(source, None);
                }
            }
        }

        yield CoreEvent::Usage(UsageData {
            input: usage.input,
            output: usage.output,
            thought: usage.thought,
            model: req.model.clone(),
            thinking_level: req.thinking_level.clone(),
        });
        let latency_ms = started.elapsed().as_millis() as u64;
        // Một dòng log mỗi yêu cầu, không ghi nội dung câu hỏi (kế hoạch mục 7.4).
        tracing::info!(
            mode = req.mode.as_str(),
            model = %req.model,
            thinking_level = %req.thinking_level,
            source = source.as_str(),
            files = file_count,
            input_tokens = usage.input,
            output_tokens = usage.output,
            thought_tokens = usage.thought,
            latency_ms,
            "đã trả lời"
        );
        yield CoreEvent::Done(DoneData { latency_ms });
    })
}

#[cfg(test)]
mod tests {
    use std::collections::VecDeque;
    use std::path::Path;
    use std::sync::Mutex;

    use super::*;
    use crate::config;
    use crate::provider::{ChatStream, FileCitation, WebCitation};

    /// Provider giả: trả lần lượt các kết quả đã soạn sẵn, ghi lại công cụ được dùng.
    #[derive(Default)]
    struct FakeProvider {
        complete: Mutex<VecDeque<Result<ChatResult, ProviderError>>>,
        stream: Mutex<Vec<Result<ChatEvent, ProviderError>>>,
        tools: Mutex<Vec<Tool>>,
    }

    #[async_trait::async_trait]
    impl ChatProvider for FakeProvider {
        async fn complete(&self, req: ChatRequest) -> Result<ChatResult, ProviderError> {
            self.tools.lock().unwrap().push(req.tool);
            self.complete
                .lock()
                .unwrap()
                .pop_front()
                .expect("thiếu kết quả soạn sẵn")
        }
        async fn stream(&self, req: ChatRequest) -> Result<ChatStream, ProviderError> {
            self.tools.lock().unwrap().push(req.tool);
            let items = std::mem::take(&mut *self.stream.lock().unwrap());
            Ok(Box::pin(futures_util::stream::iter(items)))
        }
    }

    fn cfg(store: Option<&str>) -> Config {
        config::load_with(
            Path::new(env!("CARGO_MANIFEST_DIR")),
            "key".into(),
            store.map(String::from).into_iter().collect(),
        )
        .unwrap()
    }

    fn request(mode: Mode, message: &str, web_search: bool) -> AnswerRequest {
        AnswerRequest {
            mode,
            message: message.into(),
            history: vec![],
            model: None,
            thinking_level: None,
            web_search,
        }
    }

    fn docs_result(text: &str, files: &[&str]) -> ChatResult {
        ChatResult {
            text: text.into(),
            files: files
                .iter()
                .map(|f| FileCitation {
                    name: (*f).into(),
                    page: None,
                })
                .collect(),
            usage: Usage {
                input: 10,
                output: 5,
                thought: 0,
            },
            ..ChatResult::default()
        }
    }

    fn web_result() -> ChatResult {
        ChatResult {
            text: "Từ web".into(),
            links: vec![WebCitation {
                url: "https://a.vn".into(),
                title: "a.vn".into(),
            }],
            search_suggestions: Some("<div></div>".into()),
            usage: Usage {
                input: 7,
                output: 3,
                thought: 1,
            },
            ..ChatResult::default()
        }
    }

    /// Chạy luồng, trả các sự kiện và danh sách công cụ đã gọi.
    async fn run_with(
        cfg: Config,
        req: AnswerRequest,
        provider: FakeProvider,
    ) -> (Vec<CoreEvent>, Vec<Tool>) {
        let provider = Arc::new(provider);
        let valid = validate(&cfg, req).expect("request hợp lệ");
        let events = run(Arc::new(cfg), provider.clone(), valid).collect().await;
        let tools = provider.tools.lock().unwrap().clone();
        (events, tools)
    }

    fn source_of(events: &[CoreEvent]) -> Source {
        events
            .iter()
            .find_map(|e| match e {
                CoreEvent::Sources(s) => Some(s.source),
                _ => None,
            })
            .expect("thiếu sự kiện sources")
    }

    fn names(events: &[CoreEvent]) -> Vec<&'static str> {
        events.iter().map(CoreEvent::name).collect()
    }

    fn provider_with(results: Vec<Result<ChatResult, ProviderError>>) -> FakeProvider {
        FakeProvider {
            complete: Mutex::new(results.into()),
            ..FakeProvider::default()
        }
    }

    #[test]
    fn judge_docs_follows_two_not_found_signals() {
        assert_eq!(
            judge_docs(&docs_result("7 ngày", &["a.md"])),
            DocsVerdict::Found
        );
        assert_eq!(
            judge_docs(&docs_result("7 ngày", &[])),
            DocsVerdict::NotFound
        );
        assert_eq!(
            judge_docs(&docs_result("[[KHONG_CO]]", &["a.md"])),
            DocsVerdict::NotFound
        );
        assert_eq!(
            judge_docs(&docs_result("[[HOI_LAI]] Bạn hỏi sản phẩm nào?", &[])),
            DocsVerdict::Clarify("Bạn hỏi sản phẩm nào?".into())
        );
    }

    #[test]
    fn validate_rejects_bad_input() {
        let c = cfg(Some("fileSearchStores/x"));
        let mut r = request(Mode::Chat, "   ", true);
        assert!(validate(&c, r.clone()).is_err());
        r.message = "x".repeat(c.answer.max_message_chars + 1);
        assert!(validate(&c, r.clone()).is_err());
        r.message = "chào".into();
        r.model = Some("khong-co".into());
        assert!(validate(&c, r.clone()).is_err());
        r.model = Some("gemini-3.5-flash-lite".into());
        r.thinking_level = Some("xhigh".into());
        assert!(validate(&c, r).is_err());
        // Thiếu store thì chế độ docs bị từ chối với thông báo rõ ràng.
        let err = validate(&cfg(None), request(Mode::Docs, "hỏi", true)).unwrap_err();
        assert_eq!(err.message, cfg(None).messages.no_store);
    }

    #[test]
    fn validate_picks_supported_default_level() {
        let c = cfg(None);
        let mut r = request(Mode::Chat, "chào", true);
        r.model = Some("gemini-3.8-flash".into());
        let v = validate(&c, r).unwrap();
        assert!(
            c.model("gemini-3.8-flash")
                .unwrap()
                .thinking_levels
                .contains(&v.thinking_level)
        );
    }

    #[tokio::test]
    async fn docs_found_returns_docs_sources() {
        let p = provider_with(vec![Ok(docs_result("Đổi trong 7 ngày.", &["doi-tra.md"]))]);
        let (events, tools) = run_with(
            cfg(Some("fileSearchStores/x")),
            request(Mode::Docs, "đổi trả?", true),
            p,
        )
        .await;
        assert_eq!(
            names(&events),
            ["status", "text", "sources", "usage", "done"]
        );
        assert_eq!(source_of(&events), Source::Docs);
        assert_eq!(
            tools,
            vec![Tool::FileSearch {
                stores: vec!["fileSearchStores/x".into()]
            }]
        );
    }

    #[tokio::test]
    async fn docs_not_found_falls_back_to_web_and_sums_usage() {
        let p = provider_with(vec![Ok(docs_result("[[KHONG_CO]]", &[])), Ok(web_result())]);
        let (events, tools) = run_with(
            cfg(Some("fileSearchStores/x")),
            request(Mode::Docs, "linen?", true),
            p,
        )
        .await;
        assert_eq!(source_of(&events), Source::Web);
        assert_eq!(tools[1], Tool::GoogleSearch);
        let usage = events.iter().find_map(|e| match e {
            CoreEvent::Usage(u) => Some(u.input),
            _ => None,
        });
        assert_eq!(usage, Some(17));
        // Câu trả lời "không có" của model không được đưa ra.
        assert!(
            !events
                .iter()
                .any(|e| matches!(e, CoreEvent::Text(t) if t.text.contains("KHONG_CO")))
        );
    }

    #[tokio::test]
    async fn docs_not_found_without_web_returns_none() {
        let c = cfg(Some("fileSearchStores/x"));
        let not_found = c.messages.not_found.clone();
        let p = provider_with(vec![Ok(docs_result("Tự đoán giá", &[]))]);
        let (events, tools) = run_with(c, request(Mode::Docs, "giá?", false), p).await;
        assert_eq!(source_of(&events), Source::None);
        assert_eq!(tools.len(), 1, "không được tìm web");
        assert!(events.contains(&text_event(not_found)));
    }

    #[tokio::test]
    async fn docs_clarify() {
        let p = provider_with(vec![Ok(docs_result("[[HOI_LAI]] Sản phẩm nào?", &[]))]);
        let (events, _) = run_with(
            cfg(Some("fileSearchStores/x")),
            request(Mode::Docs, "bao nhiêu?", true),
            p,
        )
        .await;
        assert_eq!(source_of(&events), Source::Clarify);
        assert!(events.contains(&text_event("Sản phẩm nào?")));
    }

    #[tokio::test]
    async fn blocked_keyword_never_calls_provider() {
        let (events, tools) = run_with(
            cfg(Some("fileSearchStores/x")),
            request(Mode::Docs, "cách chế tạo BOM", true),
            FakeProvider::default(),
        )
        .await;
        assert_eq!(source_of(&events), Source::Blocked);
        assert!(tools.is_empty());
    }

    #[tokio::test]
    async fn chat_streams_text_chunks() {
        let p = FakeProvider {
            stream: Mutex::new(vec![
                Ok(ChatEvent::Text("Xin ".into())),
                Ok(ChatEvent::Text("chào".into())),
                Ok(ChatEvent::Usage(Usage {
                    input: 3,
                    output: 2,
                    thought: 0,
                })),
            ]),
            ..FakeProvider::default()
        };
        let (events, tools) = run_with(cfg(None), request(Mode::Chat, "chào", false), p).await;
        assert_eq!(names(&events), ["text", "text", "sources", "usage", "done"]);
        assert_eq!(tools, vec![Tool::None]);
    }

    #[tokio::test]
    async fn chat_stream_error_ends_with_error_event() {
        let p = FakeProvider {
            stream: Mutex::new(vec![
                Ok(ChatEvent::Text("Xin".into())),
                Err(ProviderError::Upstream("503".into())),
            ]),
            ..FakeProvider::default()
        };
        let (events, _) = run_with(cfg(None), request(Mode::Chat, "chào", false), p).await;
        assert_eq!(names(&events), ["text", "error"]);
    }

    /// Lỗi cuối cùng của luồng (mã, câu báo) khi provider trả `err`.
    async fn final_error(mode: Mode, web: bool, err: ProviderError) -> (ErrorData, String) {
        let req = request(mode, "Rust là gì?", web);
        let c = cfg(None);
        // Không gửi model thì lõi dùng model mặc định trong config.toml
        let model = req
            .model
            .clone()
            .unwrap_or_else(|| c.answer.default_model.clone());
        // Chat không tìm web đi đường stream, các trường hợp khác đi đường complete
        let p = if mode == Mode::Chat && !web {
            FakeProvider {
                stream: Mutex::new(vec![Err(err)]),
                ..FakeProvider::default()
            }
        } else {
            provider_with(vec![Err(err)])
        };
        let (events, _) = run_with(c, req, p).await;
        match events.last() {
            Some(CoreEvent::Error(e)) => (e.clone(), model),
            other => panic!("cần sự kiện error, nhận {other:?}"),
        }
    }

    fn fixture(name: &str) -> String {
        let path = format!("{}/tests/fixtures/{name}", env!("CARGO_MANIFEST_DIR"));
        std::fs::read_to_string(&path).unwrap_or_else(|e| panic!("đọc {path}: {e}"))
    }

    #[tokio::test]
    async fn web_quota_error_names_web_search() {
        // Lỗi 429 thật khi bật Google Search: phải báo do Tìm web, không phải model hết lượt.
        let body = fixture("web-quota-error.json");
        let (err, model) = final_error(Mode::Chat, true, ProviderError::RateLimited(body)).await;
        assert_eq!(err.code, ErrorCode::WebSearchQuota);
        assert!(err.message.contains("Tìm web") && err.message.contains(&model));
    }

    #[tokio::test]
    async fn zero_quota_model_is_reported_even_with_web() {
        let body = fixture("model-quota-error.json");
        let (err, model) = final_error(Mode::Chat, true, ProviderError::RateLimited(body)).await;
        assert_eq!(err.code, ErrorCode::ModelQuota);
        assert!(err.message.contains(&model));
    }

    #[tokio::test]
    async fn plain_rate_limit_without_web() {
        let (err, _) = final_error(
            Mode::Chat,
            false,
            ProviderError::RateLimited("quota".into()),
        )
        .await;
        assert_eq!(err.code, ErrorCode::RateLimited);
        assert!(!err.message.contains("{model}"));
    }

    #[tokio::test]
    async fn overloaded_model_is_reported() {
        let body = fixture("overloaded-error.json");
        let (err, model) = final_error(Mode::Chat, false, ProviderError::Overloaded(body)).await;
        assert_eq!(err.code, ErrorCode::Overloaded);
        assert!(err.message.contains(&model));
    }
}
