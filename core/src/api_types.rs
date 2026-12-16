//! Kiểu dữ liệu giữa khối api (FastAPI) và lõi Rust.
//!
//! Việc của file này: định nghĩa request `POST /answer`, các sự kiện SSE
//! (status, text, sources, usage, done, error) và response `GET /models`.
//! Định dạng theo docs/ke-hoach-llm-gateway.md mục 7.3. Đây là "hợp đồng" với khối api:
//! đổi ở đây thì `api/app/schemas.py` và `api/app/services/core_client.py` phải đổi theo.
