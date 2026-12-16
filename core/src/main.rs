//! Điểm khởi động lõi Rust.
//!
//! Việc của file này: đọc cấu hình (`config.toml`, biến môi trường), khai báo route HTTP
//! rồi khởi động máy chủ axum. Lõi chỉ nhận yêu cầu từ khối api trong mạng nội bộ Docker,
//! không mở ra Internet.
//! Route (docs/ke-hoach-llm-gateway.md mục 7.3):
//!   POST /answer   trả lời một tin nhắn, trả về SSE
//!   GET  /models   danh sách model và mức suy luận cho phép
//!   GET  /healthz  kiểm tra còn sống

mod answer; // Luồng trả lời: kiểm tra đầu vào, docs → web/none, chat tự do
mod api_types; // Kiểu dữ liệu JSON và sự kiện SSE trao đổi với khối api
mod config; // Nạp config.toml, biến môi trường và các file prompt
mod gemini; // Gọi Gemini Interactions API
mod provider; // Trait chung cho mọi nhà cung cấp LLM

use std::convert::Infallible;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

use axum::extract::State;
use axum::extract::rejection::JsonRejection;
use axum::http::StatusCode;
use axum::response::sse::{Event, KeepAlive, Sse};
use axum::response::{IntoResponse, Response};
use axum::routing::{get, post};
use axum::{Json, Router};
use futures_util::StreamExt;

use crate::api_types::{AnswerRequest, ErrorCode, ErrorData, ModelInfo, ModelsResponse};
use crate::config::Config;
use crate::gemini::{GeminiProvider, RetryPolicy};
use crate::provider::ChatProvider;

/// Dữ liệu dùng chung cho mọi request.
#[derive(Clone)]
struct AppState {
    config: Arc<Config>,
    provider: Arc<dyn ChatProvider>,
}

#[tokio::main]
async fn main() {
    tracing_subscriber::fmt()
        .with_env_filter(
            tracing_subscriber::EnvFilter::try_from_default_env().unwrap_or_else(|_| "info".into()),
        )
        // Chỉ tô màu khi chạy trong terminal; trong Docker log là chữ thường cho dễ đọc.
        .with_ansi(std::io::IsTerminal::is_terminal(&std::io::stdout()))
        .init();

    // Thư mục chứa config.toml và prompts/; mặc định là thư mục đang chạy.
    let dir = std::env::var("CORE_CONFIG_DIR").map_or_else(|_| PathBuf::from("."), PathBuf::from);
    let config = match config::load(&dir) {
        Ok(c) => c,
        Err(e) => {
            tracing::error!("không khởi động được: {e}");
            std::process::exit(1);
        }
    };
    if config.file_search_stores.is_empty() {
        tracing::warn!("chưa đặt FILE_SEARCH_STORES: chế độ Tài liệu sẽ báo lỗi");
    } else {
        tracing::info!(stores = ?config.file_search_stores, "chế độ Tài liệu tìm trong các kho");
    }

    let provider = GeminiProvider::new(
        config.gemini.interactions_url.clone(),
        config.gemini_api_key.clone(),
        Duration::from_secs(config.server.gemini_timeout_secs),
        RetryPolicy {
            attempts: config.gemini.retry_attempts,
            base_delay: Duration::from_millis(config.gemini.retry_base_delay_ms),
        },
    );
    let port = config.server.port;
    let state = AppState {
        config: Arc::new(config),
        provider: Arc::new(provider),
    };

    let listener = tokio::net::TcpListener::bind(("0.0.0.0", port))
        .await
        .unwrap_or_else(|e| panic!("không mở được cổng {port}: {e}"));
    tracing::info!("core chạy ở cổng {port}");
    axum::serve(listener, router(state))
        .with_graceful_shutdown(shutdown_signal())
        .await
        .expect("máy chủ dừng bất thường");
}

fn router(state: AppState) -> Router {
    Router::new()
        .route("/answer", post(answer_handler))
        .route("/models", get(models_handler))
        .route("/healthz", get(|| async { "ok" }))
        .with_state(state)
}

/// `POST /answer`: lỗi đầu vào trả 400 `{code, message}`; hợp lệ thì trả SSE.
async fn answer_handler(
    State(state): State<AppState>,
    payload: Result<Json<AnswerRequest>, JsonRejection>,
) -> Response {
    let req = match payload {
        Ok(Json(req)) => req,
        Err(e) => {
            return bad_request(ErrorData {
                code: ErrorCode::Invalid,
                message: format!("Request không hợp lệ: {}", e.body_text()),
            });
        }
    };
    let valid = match answer::validate(&state.config, req) {
        Ok(v) => v,
        Err(e) => return bad_request(e),
    };
    let events = answer::run(state.config.clone(), state.provider.clone(), valid)
        .map(|e| Ok::<_, Infallible>(Event::default().event(e.name()).data(e.data_json())));
    // KeepAlive gửi dòng chú thích định kỳ để kết nối không bị cắt khi Gemini suy nghĩ lâu.
    Sse::new(events)
        .keep_alive(KeepAlive::default())
        .into_response()
}

fn bad_request(error: ErrorData) -> Response {
    (StatusCode::BAD_REQUEST, Json(error)).into_response()
}

/// `GET /models`: danh sách model và mức suy luận cho giao diện.
async fn models_handler(State(state): State<AppState>) -> Json<ModelsResponse> {
    let cfg = &state.config;
    Json(ModelsResponse {
        default_model: cfg.answer.default_model.clone(),
        default_thinking_level: cfg.answer.default_thinking_level.clone(),
        models: cfg
            .models
            .iter()
            .map(|m| ModelInfo {
                id: m.id.clone(),
                label: m.label.clone(),
                thinking_levels: m.thinking_levels.clone(),
            })
            .collect(),
    })
}

/// Dừng gọn khi nhận Ctrl+C hoặc SIGTERM (lệnh `docker compose stop`).
async fn shutdown_signal() {
    let ctrl_c = async {
        let _ = tokio::signal::ctrl_c().await;
    };
    #[cfg(unix)]
    let terminate = async {
        if let Ok(mut s) = tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate())
        {
            s.recv().await;
        }
    };
    #[cfg(not(unix))]
    let terminate = std::future::pending::<()>();
    tokio::select! {
        _ = ctrl_c => {},
        _ = terminate => {},
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use axum::body::Body;
    use axum::http::Request;
    use tower::ServiceExt;

    fn test_router() -> Router {
        let config = config::load_with(
            std::path::Path::new(env!("CARGO_MANIFEST_DIR")),
            "key".into(),
            Vec::new(),
        )
        .unwrap();
        let provider = GeminiProvider::new(
            "http://127.0.0.1:9".into(),
            "key".into(),
            Duration::from_secs(1),
            RetryPolicy {
                attempts: 0,
                base_delay: Duration::from_millis(1),
            },
        );
        router(AppState {
            config: Arc::new(config),
            provider: Arc::new(provider),
        })
    }

    async fn call(req: Request<Body>) -> (StatusCode, String) {
        let resp = test_router().oneshot(req).await.unwrap();
        let status = resp.status();
        let bytes = axum::body::to_bytes(resp.into_body(), usize::MAX)
            .await
            .unwrap();
        (status, String::from_utf8(bytes.to_vec()).unwrap())
    }

    fn post_answer(body: &str) -> Request<Body> {
        Request::post("/answer")
            .header("content-type", "application/json")
            .body(Body::from(body.to_string()))
            .unwrap()
    }

    #[tokio::test]
    async fn models_lists_config() {
        let (status, body) = call(Request::get("/models").body(Body::empty()).unwrap()).await;
        assert_eq!(status, StatusCode::OK);
        assert!(body.contains("gemini-3.5-flash-lite"));
    }

    #[tokio::test]
    async fn bad_json_and_bad_model_return_400() {
        let (status, body) = call(post_answer(r#"{"mode":"lạ","message":"x"}"#)).await;
        assert_eq!(status, StatusCode::BAD_REQUEST);
        assert!(body.contains("\"invalid\""));
        let (status, _) = call(post_answer(
            r#"{"mode":"chat","message":"x","model":"khong-co"}"#,
        ))
        .await;
        assert_eq!(status, StatusCode::BAD_REQUEST);
    }

    #[tokio::test]
    async fn unreachable_gemini_gives_error_event() {
        let (status, body) = call(post_answer(
            r#"{"mode":"chat","message":"chào","web_search":false}"#,
        ))
        .await;
        assert_eq!(status, StatusCode::OK);
        assert!(body.contains("event: error"), "{body}");
    }
}
