//! Cài `ChatProvider` cho Gemini qua Interactions API.
//!
//! Việc của file này:
//! - dựng JSON request: model, system_instruction, input (lịch sử), tools, generation_config;
//! - gọi `POST https://generativelanguage.googleapis.com/v1beta/interactions`;
//! - đọc response: chữ, trích dẫn file (`file_citation`), nguồn web (`url_citation`),
//!   `search_suggestions`, số token (`usage`);
//! - đọc stream SSE (`step.delta`, `interaction.completed`, `error`, `done`) cho chế độ chat tự do.
//!
//! Tên trường theo tài liệu gốc: https://aistudio.google.com/api-reference/interactions-api/create-interaction
//! và đã kiểm bằng lời gọi thật ngày 16/12/2026 (response lưu ở `tests/fixtures/`).
//! Riêng dạng response Google Search lấy theo ví dụ ở https://aistudio.google.com/docs/google-search
//! vì gói miễn phí chưa gọi được (429).

use std::time::Duration;

use eventsource_stream::Eventsource;
use futures_util::{Stream, StreamExt};
use serde_json::{Value, json};

use crate::provider::{
    ChatEvent, ChatProvider, ChatRequest, ChatResult, ChatStream, FileCitation, ProviderError,
    Role, Tool, Usage, WebCitation,
};

/// Cách tự thử lại khi Gemini báo quá tải (503), đọc từ `config.toml` mục `[gemini]`.
#[derive(Debug, Clone, Copy)]
pub struct RetryPolicy {
    pub attempts: u32,
    pub base_delay: Duration,
}

impl RetryPolicy {
    /// Thời gian chờ trước lần thử lại thứ `n` (tính từ 0): 1s, 2s, 4s... (exponential backoff,
    /// https://aistudio.google.com/docs/troubleshooting).
    fn delay(&self, n: u32) -> Duration {
        self.base_delay.saturating_mul(2u32.saturating_pow(n))
    }
}

/// Gọi Gemini bằng một `reqwest::Client` dùng chung (giữ kết nối để gọi nhanh hơn).
pub struct GeminiProvider {
    client: reqwest::Client,
    url: String,
    api_key: String,
    timeout: Duration,
    retry: RetryPolicy,
}

impl GeminiProvider {
    pub fn new(url: String, api_key: String, timeout: Duration, retry: RetryPolicy) -> Self {
        Self {
            client: reqwest::Client::new(),
            url,
            api_key,
            timeout,
            retry,
        }
    }

    /// Gửi request; Gemini quá tải (503) thì chờ rồi thử lại tối đa `retry.attempts` lần.
    /// Chỉ thử lại trước khi nhận được câu trả lời, nên người dùng không thấy chữ bị lặp.
    async fn send(&self, body: &Value) -> Result<reqwest::Response, ProviderError> {
        let mut attempt = 0;
        loop {
            match self.send_once(body).await {
                Err(ProviderError::Overloaded(_)) if attempt < self.retry.attempts => {
                    let wait = self.retry.delay(attempt);
                    tracing::info!(
                        attempt = attempt + 1,
                        wait_ms = wait.as_millis() as u64,
                        "Gemini quá tải, thử lại"
                    );
                    tokio::time::sleep(wait).await;
                    attempt += 1;
                }
                other => return other,
            }
        }
    }

    /// Gửi request một lần, trả lỗi đã phân loại nếu HTTP không thành công.
    async fn send_once(&self, body: &Value) -> Result<reqwest::Response, ProviderError> {
        let request = self
            .client
            .post(&self.url)
            .header("x-goog-api-key", &self.api_key)
            .json(body)
            .send();
        // Giới hạn thời gian chờ đến khi Gemini trả header (với stream: lúc bắt đầu trả lời).
        let resp = tokio::time::timeout(self.timeout, request)
            .await
            .map_err(|_| ProviderError::Timeout)?
            .map_err(map_reqwest_error)?;
        let status = resp.status();
        if status.is_success() {
            return Ok(resp);
        }
        let text = resp.text().await.unwrap_or_default();
        // Log nguyên văn để sửa tên trường khi Google đổi API (kế hoạch mục 7.4).
        // Ghi cả model và có dùng công cụ nào không: lỗi 429 phụ thuộc cả hai (hạn mức model, Tìm web)
        tracing::warn!(
            status = status.as_u16(),
            model = body["model"].as_str().unwrap_or_default(),
            tools = %body["tools"],
            body = %text,
            "Gemini trả lỗi"
        );
        Err(map_http_error(status.as_u16(), text))
    }
}

#[async_trait::async_trait]
impl ChatProvider for GeminiProvider {
    async fn complete(&self, req: ChatRequest) -> Result<ChatResult, ProviderError> {
        let body = build_body(&req, false);
        let work = async {
            let resp = self.send(&body).await?;
            resp.json::<Value>().await.map_err(map_reqwest_error)
        };
        let value = tokio::time::timeout(self.timeout, work)
            .await
            .map_err(|_| ProviderError::Timeout)??;
        Ok(parse_interaction(&value))
    }

    async fn stream(&self, req: ChatRequest) -> Result<ChatStream, ProviderError> {
        let body = build_body(&req, true);
        let resp = self.send(&body).await?;
        Ok(parse_stream(resp.bytes_stream(), self.timeout))
    }
}

/// Dựng JSON request theo Interactions API (kế hoạch mục 6.1, 6.3, 6.4).
pub fn build_body(req: &ChatRequest, stream: bool) -> Value {
    let mut input: Vec<Value> = req
        .history
        .iter()
        .map(|t| {
            let kind = match t.role {
                Role::User => "user_input",
                Role::Model => "model_output",
            };
            text_turn(kind, &t.text)
        })
        .collect();
    input.push(text_turn("user_input", &req.message));

    let mut body = json!({
        "model": req.model,
        "system_instruction": req.system_instruction,
        "input": input,
        "generation_config": {
            "thinking_level": req.thinking_level,
            "max_output_tokens": req.max_output_tokens,
        },
        // Không lưu hội thoại phía Google: lịch sử do khối api giữ.
        "store": false,
    });
    match &req.tool {
        Tool::None => {}
        Tool::FileSearch { stores } => {
            body["tools"] = json!([{"type": "file_search", "file_search_store_names": stores}]);
        }
        Tool::GoogleSearch => body["tools"] = json!([{"type": "google_search"}]),
    }
    if stream {
        body["stream"] = json!(true);
    }
    body
}

fn text_turn(kind: &str, text: &str) -> Value {
    json!({"type": kind, "content": [{"type": "text", "text": text}]})
}

/// Đọc response không stream:
/// `steps[]` → `model_output` → `content[]` text + `annotations`; `google_search_result` → `search_suggestions`.
pub fn parse_interaction(value: &Value) -> ChatResult {
    let mut result = ChatResult {
        usage: parse_usage(&value["usage"]),
        ..ChatResult::default()
    };
    let mut suggestions: Vec<String> = Vec::new();

    for step in array(&value["steps"]) {
        match step["type"].as_str() {
            Some("model_output") => {
                for part in array(&step["content"]) {
                    if part["type"] != "text" {
                        continue;
                    }
                    if let Some(text) = part["text"].as_str() {
                        result.text.push_str(text);
                    }
                    collect_citations(&part["annotations"], &mut result);
                }
            }
            Some("google_search_result") => {
                for item in array(&step["result"]) {
                    if let Some(html) = item["search_suggestions"].as_str() {
                        suggestions.push(html.to_string());
                    }
                }
            }
            _ => {}
        }
    }
    if !suggestions.is_empty() {
        result.search_suggestions = Some(suggestions.join("\n"));
    }
    result
}

/// Gom trích dẫn file và web, bỏ trùng (một file thường được trích nhiều đoạn).
fn collect_citations(annotations: &Value, result: &mut ChatResult) {
    for a in array(annotations) {
        match a["type"].as_str() {
            Some("file_citation") => {
                let Some(name) = a["file_name"].as_str() else {
                    continue;
                };
                let file = FileCitation {
                    name: name.to_string(),
                    page: a["page_number"].as_u64().map(|p| p as u32),
                };
                if !result.files.contains(&file) {
                    result.files.push(file);
                }
            }
            Some("url_citation") => {
                let Some(url) = a["url"].as_str() else {
                    continue;
                };
                if result.links.iter().any(|l| l.url == url) {
                    continue;
                }
                let title = a["title"].as_str().unwrap_or(url);
                result.links.push(WebCitation {
                    url: url.to_string(),
                    title: title.to_string(),
                });
            }
            _ => {}
        }
    }
}

fn parse_usage(usage: &Value) -> Usage {
    let n = |key: &str| usage[key].as_u64().unwrap_or(0);
    Usage {
        input: n("total_input_tokens"),
        output: n("total_output_tokens"),
        thought: n("total_thought_tokens"),
    }
}

fn array(value: &Value) -> &[Value] {
    value.as_array().map(Vec::as_slice).unwrap_or(&[])
}

/// Kết quả đọc một sự kiện SSE của Gemini.
#[derive(Debug, PartialEq, Eq)]
enum StreamStep {
    Event(ChatEvent),
    Error(ProviderError),
    Done,
    Skip,
}

/// Đọc stream SSE của Gemini thành chuỗi `ChatEvent` (kế hoạch mục 6.4).
/// `idle` là thời gian tối đa chờ giữa hai sự kiện; nhận dòng byte bất kỳ để test bằng fixture.
pub fn parse_stream<S, B, E>(bytes: S, idle: Duration) -> ChatStream
where
    S: Stream<Item = Result<B, E>> + Send + 'static,
    B: AsRef<[u8]> + Send + 'static,
    E: std::fmt::Display + Send + 'static,
{
    let mut events = Box::pin(bytes.eventsource());
    Box::pin(async_stream::stream! {
        loop {
            let event = match tokio::time::timeout(idle, events.next()).await {
                Err(_) => { yield Err(ProviderError::Timeout); break; }
                Ok(None) => break,
                Ok(Some(Err(e))) => { yield Err(ProviderError::Upstream(e.to_string())); break; }
                Ok(Some(Ok(event))) => event,
            };
            match read_stream_event(&event.event, &event.data) {
                StreamStep::Event(e) => yield Ok(e),
                StreamStep::Error(e) => { yield Err(e); break; }
                StreamStep::Done => break,
                StreamStep::Skip => {}
            }
        }
    })
}

fn read_stream_event(name: &str, data: &str) -> StreamStep {
    if name == "done" {
        return StreamStep::Done;
    }
    let Ok(value) = serde_json::from_str::<Value>(data) else {
        return StreamStep::Skip;
    };
    match name {
        // Chỉ lấy chữ; `thought_summary`, chữ ký suy luận, trích dẫn bỏ qua ở chế độ chat.
        "step.delta" if value["delta"]["type"] == "text" => value["delta"]["text"]
            .as_str()
            .map(|t| StreamStep::Event(ChatEvent::Text(t.to_string())))
            .unwrap_or(StreamStep::Skip),
        "interaction.completed" => StreamStep::Event(ChatEvent::Usage(parse_usage(
            &value["interaction"]["usage"],
        ))),
        "error" => {
            let message = value["error"]["message"]
                .as_str()
                .unwrap_or(data)
                .to_string();
            tracing::warn!(body = %data, "Gemini báo lỗi giữa stream");
            StreamStep::Error(match value["error"]["code"].as_str() {
                Some("too_many_requests") => ProviderError::RateLimited(message),
                Some("service_unavailable") => ProviderError::Overloaded(message),
                _ => ProviderError::Upstream(message),
            })
        }
        _ => StreamStep::Skip,
    }
}

fn map_http_error(status: u16, body: String) -> ProviderError {
    match status {
        429 => ProviderError::RateLimited(body),
        503 => ProviderError::Overloaded(body),
        400 => ProviderError::BadRequest(body),
        _ => ProviderError::Upstream(format!("HTTP {status}: {body}")),
    }
}

fn map_reqwest_error(e: reqwest::Error) -> ProviderError {
    if e.is_timeout() {
        ProviderError::Timeout
    } else {
        ProviderError::Upstream(e.to_string())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::provider::Turn;

    fn fixture(name: &str) -> String {
        let path = format!("{}/tests/fixtures/{name}", env!("CARGO_MANIFEST_DIR"));
        std::fs::read_to_string(&path).unwrap_or_else(|e| panic!("đọc {path}: {e}"))
    }

    async fn collect_stream(name: &str) -> Vec<Result<ChatEvent, ProviderError>> {
        let bytes =
            futures_util::stream::iter(vec![Ok::<_, std::io::Error>(fixture(name).into_bytes())]);
        parse_stream(bytes, Duration::from_secs(5)).collect().await
    }

    fn sample_request(tool: Tool) -> ChatRequest {
        ChatRequest {
            model: "gemini-3.5-flash-lite".into(),
            thinking_level: "low".into(),
            system_instruction: "hướng dẫn".into(),
            history: vec![
                Turn {
                    role: Role::User,
                    text: "hỏi 1".into(),
                },
                Turn {
                    role: Role::Model,
                    text: "đáp 1".into(),
                },
            ],
            message: "hỏi 2".into(),
            tool,
            max_output_tokens: 2048,
        }
    }

    #[test]
    fn body_has_history_tool_and_config() {
        let body = build_body(
            &sample_request(Tool::FileSearch {
                stores: vec!["fileSearchStores/x".into(), "fileSearchStores/y".into()],
            }),
            false,
        );
        assert_eq!(body["input"].as_array().unwrap().len(), 3);
        assert_eq!(body["input"][1]["type"], "model_output");
        assert_eq!(body["input"][2]["content"][0]["text"], "hỏi 2");
        assert_eq!(
            body["tools"][0]["file_search_store_names"],
            json!(["fileSearchStores/x", "fileSearchStores/y"])
        );
        assert_eq!(body["generation_config"]["thinking_level"], "low");
        assert_eq!(body["store"], false);
        assert!(body.get("stream").is_none());
    }

    #[test]
    fn body_for_chat_stream_has_no_tools() {
        let body = build_body(&sample_request(Tool::None), true);
        assert!(body.get("tools").is_none());
        assert_eq!(body["stream"], true);
        let web = build_body(&sample_request(Tool::GoogleSearch), false);
        assert_eq!(web["tools"][0]["type"], "google_search");
    }

    #[test]
    fn parses_docs_response_with_file_citation() {
        let value: Value = serde_json::from_str(&fixture("docs.json")).unwrap();
        let r = parse_interaction(&value);
        assert!(r.text.contains("30%"));
        assert_eq!(
            r.files,
            vec![FileCitation {
                name: "chinh-sach-doi-tra.md".into(),
                page: None
            }]
        );
        assert_eq!(r.usage.input, 248);
        assert_eq!(r.usage.output, 97);
    }

    #[test]
    fn parses_docs_not_found() {
        let value: Value = serde_json::from_str(&fixture("docs-not-found.json")).unwrap();
        let r = parse_interaction(&value);
        assert_eq!(r.text.trim(), "[[KHONG_CO]]");
        assert!(r.files.is_empty());
    }

    /// Ví dụ chép từ https://aistudio.google.com/docs/google-search (gói miễn phí chưa gọi được).
    #[test]
    fn parses_web_response_from_google_docs_example() {
        let value = json!({"steps": [
            {"type": "google_search_call", "arguments": {"queries": ["UEFA Euro 2024 winner"]}},
            {"type": "google_search_result", "call_id": "search_001",
             "result": [{"search_suggestions": "<div>gợi ý</div>"}]},
            {"type": "model_output", "content": [{"type": "text", "text": "Spain won Euro 2024.",
             "annotations": [
                {"type": "url_citation", "url": "https://www.uefa.com/a", "title": "uefa.com", "start_index": 0, "end_index": 10},
                {"type": "url_citation", "url": "https://www.uefa.com/a", "title": "uefa.com", "start_index": 11, "end_index": 19}
             ]}]}
        ]});
        let r = parse_interaction(&value);
        assert_eq!(r.text, "Spain won Euro 2024.");
        assert_eq!(r.links.len(), 1, "link trùng phải gộp");
        assert_eq!(r.links[0].title, "uefa.com");
        assert_eq!(r.search_suggestions.as_deref(), Some("<div>gợi ý</div>"));
    }

    #[tokio::test]
    async fn reads_chat_stream() {
        let events = collect_stream("chat-stream.txt").await;
        let text: String = events
            .iter()
            .filter_map(|e| match e {
                Ok(ChatEvent::Text(t)) => Some(t.as_str()),
                _ => None,
            })
            .collect();
        assert!(text.contains("Hà Nội"));
        let usage = events.iter().find_map(|e| match e {
            Ok(ChatEvent::Usage(u)) => Some(*u),
            _ => None,
        });
        assert_eq!(usage.map(|u| u.input), Some(63));
        assert!(events.iter().all(Result::is_ok));
    }

    #[tokio::test]
    async fn stream_error_from_gemini_stops_with_error() {
        let events = collect_stream("chat-stream-error.txt").await;
        assert!(matches!(events.first(), Some(Ok(ChatEvent::Text(_)))));
        // Fixture là lỗi 503 "service_unavailable" giữa stream: model quá tải
        assert!(matches!(
            events.last(),
            Some(Err(ProviderError::Overloaded(_)))
        ));
    }

    #[test]
    fn quota_error_maps_to_rate_limited() {
        let body = fixture("web-quota-error.json");
        assert!(matches!(
            map_http_error(429, body),
            ProviderError::RateLimited(_)
        ));
        assert!(matches!(
            map_http_error(400, String::new()),
            ProviderError::BadRequest(_)
        ));
        assert!(matches!(
            map_http_error(503, fixture("overloaded-error.json")),
            ProviderError::Overloaded(_)
        ));
        assert!(matches!(
            map_http_error(500, String::new()),
            ProviderError::Upstream(_)
        ));
    }

    #[test]
    fn retry_delay_doubles() {
        let retry = RetryPolicy {
            attempts: 3,
            base_delay: Duration::from_millis(1000),
        };
        assert_eq!(retry.delay(0), Duration::from_millis(1000));
        assert_eq!(retry.delay(1), Duration::from_millis(2000));
        assert_eq!(retry.delay(2), Duration::from_millis(4000));
    }
}
