# Image Docker cho khối api FastAPI (kế hoạch mục 10.1).
#
# Theo hướng dẫn uv cho Docker (https://docs.astral.sh/uv/guides/integration/docker/)
# và FastAPI (https://fastapi.tiangolo.com/deployment/docker/):
#   build : chép uv từ image chính thức, cài thư viện đúng theo uv.lock (không có thư viện dev)
#           vào .venv; cài thư viện trước khi chép code để Docker cache lại.
#   chạy  : python:3.12-slim, người dùng không phải root; khởi động thì chạy migration
#           (alembic upgrade head) rồi uvicorn ở cổng 8000.

FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.12 /uv /bin/uv
# Biên dịch sẵn .pyc cho khởi động nhanh; chép file thay vì liên kết vì cache nằm ở ổ khác;
# dùng Python của image, không tải Python khác.
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=0
WORKDIR /app
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project --no-dev
COPY . /app
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev

FROM python:3.12-slim
RUN useradd --create-home --uid 1000 app
WORKDIR /app
COPY --from=builder --chown=app:app /app /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER app
EXPOSE 8000
# chuan-bi-db: tạo/cập nhật tài khoản Postgres llm_app (không phải superuser) để RLS có tác dụng.
# --proxy-headers: lấy IP thật của người dùng từ X-Forwarded-For do Caddy gửi (giới hạn theo IP).
# Tin mọi nguồn vì cổng api chỉ mở trong mạng nội bộ Docker, chỉ Caddy gọi tới.
CMD ["sh", "-c", "alembic upgrade head && python -m app.cli chuan-bi-db && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips=*"]
