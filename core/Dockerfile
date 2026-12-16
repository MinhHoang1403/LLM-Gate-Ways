# Image Docker cho lõi Rust. Viết ở bước 4 của kế hoạch (docs/ke-hoach-llm-gateway.md mục 10).
#
# Cách build đã chọn (nguồn: README cargo-chef https://docs.rs/crate/cargo-chef/latest,
# hướng dẫn Vercel https://vercel.com/kb/guide/deploy-rust-on-vercel-with-docker):
#   tầng planner : cargo chef prepare  → tạo "công thức" danh sách thư viện
#   tầng builder : cargo chef cook      → build sẵn thư viện (được cache), rồi build code
#   tầng chạy    : gcr.io/distroless/cc-debian12:nonroot, chỉ chép file chạy + config.toml + prompts/
# Lưu ý: mọi tầng dùng cùng một phiên bản Rust, nếu không cache của cargo-chef không dùng được.
