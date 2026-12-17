"""한국환경공단 전기자동차 충전소 정보 API (data.go.kr 15076352) 최소 클라이언트.

키는 프로젝트 루트 .env 의 DATA_GO_KR_KEY 에서 읽는다 (커밋 금지).
"""
import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://apis.data.go.kr/B552584/EvCharger"


def api_key():
    key = os.environ.get("DATA_GO_KR_KEY")
    if key:
        return key
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith("DATA_GO_KR_KEY="):
            return line.split("=", 1)[1].strip()
    raise RuntimeError("DATA_GO_KR_KEY 가 .env 에 없음")


def call(op, retries=3, **params):
    """op: getChargerInfo | getChargerStatus. JSON 을 dict 로 돌려준다."""
    q = {"serviceKey": api_key(), "dataType": "JSON", "pageNo": 1, "numOfRows": 10, **params}
    url = f"{BASE}/{op}?{urllib.parse.urlencode(q)}"
    last = None
    for i in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                body = r.read().decode("utf-8")
            try:
                return json.loads(body)
            except json.JSONDecodeError:
                raise RuntimeError(f"JSON 아님 (앞 300자): {body[:300]}")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 * (i + 1))
    raise last


def items(resp):
    """응답에서 item 리스트를 꺼낸다 (구조가 문서에 없어 방어적으로)."""
    if "items" in resp:
        it = resp["items"]
        it = it.get("item", it) if isinstance(it, dict) else it
        return it if isinstance(it, list) else [it]
    body = resp.get("response", {}).get("body", {})
    it = body.get("items", {})
    it = it.get("item", []) if isinstance(it, dict) else it
    return it if isinstance(it, list) else [it]
