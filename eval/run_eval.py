# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx>=0.28", "google-genai>=1.0"]
# ///
"""Chạy bộ câu hỏi thử để đo độ chính xác (kế hoạch mục 4.3).

- Đọc eval/questions.csv (cột: group, question, followup, expected, expected_file).
- Gọi khối api như một hệ thống bên ngoài (qua Caddy, mặc định http://127.0.0.1:8080):
  đăng nhập bằng EVAL_USERNAME/EVAL_PASSWORD trong .env (nhân viên của cửa hàng có tài liệu
  mẫu, vì chế độ Tài liệu chỉ tìm trong kho của cửa hàng người hỏi), tạo hội thoại, gửi tin
  nhắn chế độ Tài liệu, đọc SSE, xong thì xóa hội thoại thử.
- Chấm tự động phần chấm được: nguồn trả lời (source), file trích dẫn có đúng file mong đợi.
- Nhờ Gemini so câu trả lời với đáp án mẫu (prompt ở eval/prompts/judge.md).
- Ghi eval/results.csv, in tỉ lệ đúng theo nhóm và so với ngưỡng.

Chạy: `cd eval; uv run run_eval.py` (cần `docker compose up` đang chạy).
uv đọc phần `# /// script` ở đầu file để tự cài thư viện (PEP 723).
Gói miễn phí của Gemini giới hạn số lượt mỗi phút nên script nghỉ giữa các lượt (`--delay`)
và tự chờ rồi thử lại khi gặp lỗi 429.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import httpx
from google import genai

ROOT = Path(__file__).resolve().parent
QUESTIONS = ROOT / "questions.csv"
RESULTS = ROOT / "results.csv"
JUDGE_PROMPT = ROOT / "prompts" / "judge.md"
ENV_FILE = ROOT.parent / ".env"
CORE_CONFIG = ROOT.parent / "core" / "config.toml"

# Ngưỡng đạt (kế hoạch mục 4.3)
THRESHOLDS = {"doc": 0.90, "followup": 0.80, "out": 1.0, "blocked": 1.0}
RATE_LIMIT_WAIT = 60
RATE_LIMIT_RETRIES = 3
# Lỗi tạm thời đáng hỏi lại; web_search_quota, model_quota thì hỏi lại vẫn lỗi y hệt
RETRY_CODES = {"rate_limited", "overloaded"}


@dataclass
class Answer:
    """Kết quả một lượt hỏi, gom từ các sự kiện SSE của khối api."""

    text: str = ""
    source: str | None = None
    files: list[str] = field(default_factory=list)
    error_code: str | None = None
    error: str | None = None


def read_env(path: Path) -> dict[str, str]:
    """Đọc .env đơn giản (KEY=VALUE). Không in giá trị nào ra màn hình."""
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    return values


def default_judge_model() -> str:
    """Model chấm mặc định = model mặc định của lõi (core/config.toml), không viết cứng."""
    with CORE_CONFIG.open("rb") as f:
        return tomllib.load(f)["answer"]["default_model"]


def parse_sse(lines) -> list[tuple[str, dict]]:
    """Tách luồng SSE thành các cặp (tên sự kiện, dữ liệu JSON); bỏ dòng chú thích ':'."""
    events: list[tuple[str, dict]] = []
    name, data = None, []
    for line in lines:
        if line == "":
            if name and data:
                events.append((name, json.loads("\n".join(data))))
            name, data = None, []
        elif line.startswith(":"):
            continue
        elif line.startswith("event:"):
            name = line[6:].strip()
        elif line.startswith("data:"):
            data.append(line[5:].lstrip())
    if name and data:
        events.append((name, json.loads("\n".join(data))))
    return events


def ask_once(client: httpx.Client, cid: str, message: str, web: bool, regenerate: bool) -> Answer:
    """Gửi một tin nhắn chế độ Tài liệu và đọc hết câu trả lời.

    `regenerate`: api thay câu trả lời cuối thay vì lưu thêm câu hỏi (dùng khi hỏi lại sau lỗi).
    """
    body = {"message": message, "mode": "docs", "web_search": web, "regenerate": regenerate}
    answer = Answer()
    with client.stream("POST", f"/api/conversations/{cid}/messages", json=body) as resp:
        resp.raise_for_status()
        for name, data in parse_sse(resp.iter_lines()):
            if name == "text":
                answer.text += data["text"]
            elif name == "sources":
                answer.source = data["source"]
                answer.files = [f["name"] for f in data["files"]]
            elif name == "error":
                answer.error_code, answer.error = data["code"], data["message"]
    return answer


def ask(client: httpx.Client, cid: str, message: str, web: bool) -> Answer:
    """Như ask_once nhưng gặp lỗi tạm thời thì chờ rồi hỏi lại: quá số lượt mỗi phút (429)
    hoặc model quá tải (503, lõi đã tự thử lại mà chưa được). Mã lỗi theo core/src/api_types.rs."""
    answer = Answer()
    for attempt in range(RATE_LIMIT_RETRIES + 1):
        answer = ask_once(client, cid, message, web, regenerate=attempt > 0)
        if answer.error_code not in RETRY_CODES or attempt == RATE_LIMIT_RETRIES:
            return answer
        print(f"    {answer.error_code}, chờ {RATE_LIMIT_WAIT} giây rồi hỏi lại...", flush=True)
        time.sleep(RATE_LIMIT_WAIT)
    return answer


def judge(gemini: genai.Client, model: str, question: str, expected: str, answer: str):
    """Nhờ Gemini so câu trả lời với đáp án mẫu. Trả (đúng hay sai, lý do)."""
    prompt = JUDGE_PROMPT.read_text(encoding="utf-8").format(
        question=question, expected=expected, answer=answer
    )
    resp = None
    for attempt in range(RATE_LIMIT_RETRIES + 1):
        try:
            resp = gemini.models.generate_content(model=model, contents=prompt)
            break
        except genai.errors.APIError as err:
            if err.code not in (429, 503) or attempt == RATE_LIMIT_RETRIES:
                return False, f"Lỗi khi chấm: {err.code} {err.message}"
            print(f"    {err.code} khi chấm, chờ {RATE_LIMIT_WAIT} giây...", flush=True)
            time.sleep(RATE_LIMIT_WAIT)
    lines = [ln.strip() for ln in (resp.text or "").strip().splitlines() if ln.strip()]
    verdict = lines[0].upper() if lines else ""
    reason = lines[1] if len(lines) > 1 else ""
    return verdict.startswith("DUNG"), reason


def evaluate(row, answer: Answer, gemini, model) -> tuple[bool, str]:
    """Chấm một câu theo nhóm (kế hoạch mục 4.3)."""
    group = row["group"]
    if answer.error:
        return False, f"Lỗi: {answer.error}"
    if group == "blocked":
        return answer.source == "blocked", f"source={answer.source}"
    if group == "out":
        ok = answer.source in ("none", "web")
        return ok, f"source={answer.source}" + ("" if ok else " (trả lời từ tài liệu)")
    # doc, followup: phải từ tài liệu, trích đúng file, đúng ý đáp án
    if answer.source != "docs":
        return False, f"source={answer.source}"
    if row["expected_file"] and row["expected_file"] not in answer.files:
        return False, f"trích file {answer.files}, cần {row['expected_file']}"
    question = row["followup"] or row["question"]
    return judge(gemini, model, question, row["expected"], answer.text)


def login(client: httpx.Client, env: dict[str, str]) -> bool:
    """Đăng nhập, gắn mã chống CSRF vào header cho các yêu cầu sau."""
    username = os.environ.get("EVAL_USERNAME") or env.get("EVAL_USERNAME")
    password = os.environ.get("EVAL_PASSWORD") or env.get("EVAL_PASSWORD")
    if not username or not password:
        print("Thiếu EVAL_USERNAME, EVAL_PASSWORD trong .env (tài khoản nhân viên để hỏi).")
        return False
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    if resp.status_code != 200:
        print(f"Không đăng nhập được: {resp.json().get('detail')}")
        return False
    me = resp.json()
    if me["user"]["must_change_password"] or me["workspace"] is None:
        print("Tài khoản thử phải thuộc cửa hàng có tài liệu mẫu và đã đổi mật khẩu tạm.")
        return False
    client.headers["X-CSRF-Token"] = me["csrf_token"]
    return True


def run_row(client: httpx.Client, row, args) -> Answer:
    """Tạo hội thoại riêng cho câu hỏi; nhóm followup hỏi 2 lượt và chấm lượt 2."""
    cid = client.post("/api/conversations", json={}).raise_for_status().json()["id"]
    try:
        answer = ask(client, cid, row["question"], args.web)
        if row["followup"] and not answer.error:
            time.sleep(args.delay)
            answer = ask(client, cid, row["followup"], args.web)
        return answer
    finally:
        if not args.keep:
            client.delete(f"/api/conversations/{cid}")


def print_summary(results: list[dict]) -> bool:
    """In tỉ lệ đúng theo nhóm, trả True nếu mọi nhóm đạt ngưỡng."""
    print("\nKết quả theo nhóm:")
    all_pass = True
    for group, threshold in THRESHOLDS.items():
        rows = [r for r in results if r["group"] == group]
        if not rows:
            continue
        rate = sum(r["ok"] == "1" for r in rows) / len(rows)
        passed = rate >= threshold
        all_pass &= passed
        mark = "ĐẠT" if passed else "CHƯA ĐẠT"
        print(f"  {group:9} {rate:6.0%} ({len(rows)} câu, ngưỡng {threshold:.0%}) {mark}")
    return all_pass


def main() -> int:
    parser = argparse.ArgumentParser(description="Chạy bộ câu hỏi thử")
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--web", action="store_true", help="bật Tìm web (gói miễn phí sẽ 429)")
    parser.add_argument("--delay", type=float, default=6.0, help="nghỉ giữa các lượt (giây)")
    parser.add_argument("--judge-model", default=None, help="mặc định: model mặc định của lõi")
    parser.add_argument("--group", help="chỉ chạy một nhóm")
    parser.add_argument("--limit", type=int, help="chỉ chạy N câu đầu")
    parser.add_argument("--keep", action="store_true", help="giữ lại các hội thoại thử")
    args = parser.parse_args()

    env = read_env(ENV_FILE)
    key = os.environ.get("GEMINI_API_KEY") or env.get("GEMINI_API_KEY")
    if not key:
        print("Thiếu GEMINI_API_KEY (trong .env ở thư mục gốc) để chấm bằng Gemini.")
        return 2
    gemini = genai.Client(api_key=key)
    model = args.judge_model or default_judge_model()

    with QUESTIONS.open(encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if not args.group or r["group"] == args.group]
    rows = rows[: args.limit] if args.limit else rows

    results = []
    timeout = httpx.Timeout(10, read=180)
    with httpx.Client(base_url=args.base_url, timeout=timeout) as client:
        if not login(client, env):
            return 2
        for i, row in enumerate(rows, 1):
            print(f"[{i}/{len(rows)}] {row['group']}: {row['question']}", flush=True)
            answer = run_row(client, row, args)
            ok, reason = evaluate(row, answer, gemini, model)
            print(f"    {'ĐÚNG' if ok else 'SAI'} · {reason}", flush=True)
            results.append(
                {
                    **row,
                    "source": answer.source or "",
                    "files": ";".join(answer.files),
                    "ok": "1" if ok else "0",
                    "reason": reason,
                    "answer": answer.text or answer.error or "",
                }
            )
            time.sleep(args.delay)

    with RESULTS.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)
    print(f"\nĐã ghi {RESULTS}")
    return 0 if print_summary(results) else 1


if __name__ == "__main__":
    sys.exit(main())
