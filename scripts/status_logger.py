"""getChargerStatus(period=분)를 주기적으로 불러 상태 변화를 기록한다.

사용: python scripts/status_logger.py --interval 60 --period 2 --hours 15
- period 는 '최근 N분 안에 갱신된 충전기'를 돌려준다(1~10). interval(초)보다 길게 잡아 빈틈을 없앤다.
- 기본(변화만): data/status_changes_YYYYMMDD.jsonl 에 poll 마다 한 줄.
    {"t", "total", "calls", "refresh": {busiId: statUpdDt만 바뀐 수}, "items": [바뀐 충전기만]}
  '바뀜' = stat·nowTsdt·lastTsdt·lastTedt 중 하나라도 다름. 첫 poll 은 전부 기록(기준선).
- --raw: 예전처럼 응답 전체를 data/status_log_YYYYMMDD.jsonl 에 기록(하루 약 800MB).
- 연속 오류가 --max-errors 번이면 멈춘다(호출 한도 등에 계속 두드리지 않도록).
"""
import argparse
import json
import time
from collections import Counter
from datetime import datetime

import evapi

KEYS = ("stat", "nowTsdt", "lastTsdt", "lastTedt")


def fetch_all(period):
    first = evapi.call("getChargerStatus", period=period, pageNo=1, numOfRows=9999)
    total = int(first["totalCount"])
    rows, calls = evapi.items(first), 1
    for p in range(2, (total + 9998) // 9999 + 1):
        rows += evapi.items(evapi.call("getChargerStatus", period=period, pageNo=p, numOfRows=9999))
        calls += 1
    return total, rows, calls


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=int, default=60)
    ap.add_argument("--period", type=int, default=2)
    ap.add_argument("--hours", type=float, default=3)
    ap.add_argument("--raw", action="store_true")
    ap.add_argument("--max-errors", type=int, default=15)
    a = ap.parse_args()
    end = time.time() + a.hours * 3600
    calls = streak = 0
    last = {}  # (statId, chgerId) -> (stat, nowTsdt, lastTsdt, lastTedt, statUpdDt)
    while time.time() < end:
        t = time.time()
        now = datetime.now()
        rec = {"t": now.isoformat(timespec="seconds")}
        try:
            total, rows, c = fetch_all(a.period)
            calls += c
            streak = 0
            rec.update(total=total, calls=calls)
            if a.raw:
                rec["items"] = rows
            else:
                changed, refresh = [], Counter()
                for it in rows:
                    k = (it.get("statId"), it.get("chgerId"))
                    cur = tuple(it.get(x) for x in KEYS) + (it.get("statUpdDt"),)
                    prev = last.get(k)
                    if prev is None or prev[:4] != cur[:4]:
                        changed.append(it)
                    elif prev[4] != cur[4]:
                        refresh[it.get("busiId", "?")] += 1
                    last[k] = cur
                rec.update(changed=len(changed), refresh=dict(refresh), items=changed)
        except Exception as e:  # noqa: BLE001
            streak += 1
            rec.update(error=str(e)[:300], calls=calls)
        name = "status_log" if a.raw else "status_changes"
        path = evapi.ROOT / "data" / f"{name}_{now:%Y%m%d}.jsonl"
        path.parent.mkdir(exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        if "error" in rec:
            print(rec["t"], "ERROR", rec["error"], "calls", calls, flush=True)
            if streak >= a.max_errors:
                print(rec["t"], "STOP: 연속 오류", streak, flush=True)
                break
        else:
            print(rec["t"], rec["total"], "changed", rec.get("changed", "-"), "calls", calls, flush=True)
        time.sleep(max(0, a.interval - (time.time() - t)))


if __name__ == "__main__":
    main()
