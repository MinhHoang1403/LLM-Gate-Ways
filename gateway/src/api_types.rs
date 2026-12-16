//! Kiểu dữ liệu JSON giữa website và gateway.
//!
//! Việc của file này: định nghĩa request `POST /api/chat`, response JSON,
//! các sự kiện SSE (start, status, text, sources, done, error) và response `GET /api/config`.
//! Định dạng theo ke-hoach-llm-gateway.md mục 8.4. Đây là "hợp đồng" với website:
//! đổi ở đây là website và widget phải đổi theo.
