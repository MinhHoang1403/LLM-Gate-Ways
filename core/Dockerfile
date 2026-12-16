# Image Docker cho lõi Rust (kế hoạch mục 10.1).
#
# Build nhiều tầng theo README cargo-chef (https://github.com/LukeMathWalker/cargo-chef):
#   planner : cargo chef prepare → "công thức" danh sách thư viện
#   builder : cargo chef cook     → build sẵn thư viện (Docker cache lại, sửa code không build lại)
#             rồi build code. Image cargo-chef dựa trên image Rust đầy đủ, có trình biên dịch C
#             mà aws-lc-rs (TLS của reqwest) cần.
#   chạy    : gcr.io/distroless/cc-debian12:nonroot: chỉ có thư viện C cơ bản + chứng chỉ TLS,
#             chạy bằng người dùng không phải root. Chép file chạy + config.toml + prompts/.
# Mọi tầng dùng cùng image cargo-chef nên cùng phiên bản Rust (yêu cầu để cache dùng được).
# Tầng build và tầng chạy phải cùng bản Debian (12 "bookworm"): file chạy liên kết với glibc
# của tầng build; build trên Debian 13 (glibc 2.41) thì không chạy được trên distroless Debian 12
# (glibc 2.36), lỗi "GLIBC_2.38 not found".

FROM lukemathwalker/cargo-chef:latest-rust-1-bookworm AS chef
WORKDIR /app

FROM chef AS planner
COPY . .
RUN cargo chef prepare --recipe-path recipe.json

FROM chef AS builder
COPY --from=planner /app/recipe.json recipe.json
RUN cargo chef cook --release --recipe-path recipe.json
COPY . .
RUN cargo build --release --bin llm-core

FROM gcr.io/distroless/cc-debian12:nonroot
WORKDIR /app
COPY --from=builder /app/target/release/llm-core /app/llm-core
COPY config.toml /app/config.toml
COPY prompts /app/prompts
# Lõi đọc config.toml và prompts/ trong thư mục này (core/src/config.rs)
ENV CORE_CONFIG_DIR=/app
EXPOSE 8080
ENTRYPOINT ["/app/llm-core"]
