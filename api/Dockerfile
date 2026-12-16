# Image Docker cho khối api (FastAPI). Viết ở bước 4 của kế hoạch (docs/ke-hoach-llm-gateway.md mục 10).
#
# Cách build đã chọn (nguồn: https://fastapi.tiangolo.com/deployment/docker/ ,
# https://docs.astral.sh/uv/guides/integration/fastapi/):
#   tầng build : chép uv từ image chính thức, `uv sync --frozen --no-dev` cài thư viện vào .venv
#   tầng chạy  : python:3.12-slim, chép .venv + app/ + alembic/, chạy alembic upgrade rồi uvicorn
