from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request


DEFAULT_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
DEFAULT_MODEL = "qwen3.6-plus"


def build_request_body(model: str) -> dict:
    return {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "You are a precise assistant. Reply briefly.",
            },
            {
                "role": "user",
                "content": "请用一句话回复：阿里 Qwen API 联通测试成功。",
            },
        ],
        "temperature": 0.1,
        "stream": False,
    }


def main() -> int:
    api_key = os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        print("Missing environment variable: DASHSCOPE_API_KEY", file=sys.stderr)
        return 1

    base_url = os.getenv("DASHSCOPE_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    model = os.getenv("DASHSCOPE_MODEL", DEFAULT_MODEL)
    endpoint = f"{base_url}/chat/completions"

    payload = build_request_body(model)
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace")
        print("HTTPError:", exc.code, exc.reason, file=sys.stderr)
        print(error_body, file=sys.stderr)
        return 2
    except urllib.error.URLError as exc:
        print(f"URLError: {exc}", file=sys.stderr)
        return 3

    parsed = json.loads(raw)
    message = (
        parsed.get("choices", [{}])[0]
        .get("message", {})
        .get("content", "")
    )

    print("endpoint:", endpoint)
    print("model:", parsed.get("model", model))
    print("message:", message)
    print("raw_response:")
    print(json.dumps(parsed, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
