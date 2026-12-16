# LLM Gateway

Trang chat giống ChatGPT, Claude, Gemini: chọn model và mức suy luận của Gemini, hỏi theo tài liệu lưu trên Google (File Search, trả lời kèm nguồn) hoặc chat tự do, có thể bật tìm web.

| Khối | Công nghệ |
|---|---|
| `web/` | React + TypeScript + Vite, Tailwind CSS, shadcn/ui, assistant-ui; Caddy |
| `api/` | FastAPI, SQLAlchemy, Alembic, google-genai |
| `core/` | Rust (axum, tokio, reqwest): lõi gọi Gemini |
| `db` | PostgreSQL |

Kế hoạch chi tiết: [docs/ke-hoach-llm-gateway.md](docs/ke-hoach-llm-gateway.md).

## Cần cài

- Docker Desktop
- Rust (https://rustup.rs), Python 3.12, Node.js 20.19+ hoặc 22.12+, uv (https://docs.astral.sh/uv/) để phát triển và chạy test
- Gemini API key (https://aistudio.google.com → Get API key)

## Chạy

```powershell
Copy-Item .env.example .env   # rồi điền giá trị trong .env
docker compose up --build     # mở http://localhost:8080
```

Hướng dẫn đầy đủ (tải tài liệu, chạy bộ câu hỏi thử) sẽ được viết khi hệ thống chạy được (kế hoạch mục 10.2, bước 5).
