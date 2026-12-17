"""스냅샷 1차 분석: 상태 분포, 갱신 시각·마지막 충전 시각의 오래됨, 운영사별 차이."""
import collections
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = Path(sys.argv[1]) if len(sys.argv) > 1 else sorted((ROOT / "data").glob("snapshot_*.json"))[-1]
snap = json.loads(path.read_text(encoding="utf-8"))
rows = snap["items"]
now = datetime.fromisoformat(snap["fetched_at"])
print(f"{path.name}: {len(rows)} rows, fetched {now:%Y-%m-%d %H:%M}")


def ts(s):
    try:
        return datetime.strptime(s, "%Y%m%d%H%M%S") if s else None
    except ValueError:
        return None


def age_bucket(d):
    if d is None:
        return "없음"
    h = (now - d).total_seconds() / 3600
    for lim, name in ((1, "<1시간"), (24, "<1일"), (24 * 7, "<1주"), (24 * 30, "<1달"), (24 * 365, "<1년")):
        if h < lim:
            return name
    return "1년+"


ORDER = ["<1시간", "<1일", "<1주", "<1달", "<1년", "1년+", "없음"]
keys = collections.Counter((r["statId"], r["chgerId"]) for r in rows)
print("중복 (statId,chgerId):", sum(1 for v in keys.values() if v > 1), "/ 고유", len(keys))
print("delYn:", collections.Counter(r.get("delYn") for r in rows))
print("stat:", sorted(collections.Counter(r["stat"] for r in rows).items()))
print("chgerType:", sorted(collections.Counter(r["chgerType"] for r in rows).items()))
fast = [r for r in rows if r["chgerType"] not in ("02", "08")]  # 02=AC완속, 08=? (문서 확인 필요)
print("output(kW) top:", collections.Counter(r.get("output") for r in rows).most_common(8))


def table(title, fn):
    c = collections.Counter(age_bucket(fn(r)) for r in rows)
    print(title, " | ".join(f"{k} {c[k]:,} ({c[k] / len(rows):.1%})" for k in ORDER if c[k]))


table("statUpdDt 경과:", lambda r: ts(r["statUpdDt"]))
table("lastTedt(마지막 충전 종료) 경과:", lambda r: ts(r["lastTedt"]))
print("nowTsdt 있음(충전중):", sum(1 for r in rows if r["nowTsdt"]), " stat=3:", sum(1 for r in rows if r["stat"] == "3"))

# 운영사별: 규모, statUpdDt 1일 이내 비율, lastTedt 없음 비율, 1주 넘게 충전 기록 없음
by = collections.defaultdict(list)
for r in rows:
    by[(r["busiId"], r["busiNm"])].append(r)
print("\n운영사 수:", len(by))
print(f"{'운영사':24s} {'대수':>8s} {'상태갱신<1일':>10s} {'충전기록없음':>10s} {'충전>1주전':>10s}  stat분포")
for (bid, nm), rs in sorted(by.items(), key=lambda kv: -len(kv[1]))[:25]:
    n = len(rs)
    upd = sum(1 for r in rs if ts(r["statUpdDt"]) and (now - ts(r["statUpdDt"])).days < 1) / n
    none = sum(1 for r in rs if not r["lastTedt"]) / n
    old = sum(1 for r in rs if ts(r["lastTedt"]) and (now - ts(r["lastTedt"])).days >= 7) / n
    st = dict(collections.Counter(r["stat"] for r in rs).most_common(4))
    print(f"{(bid + ' ' + nm)[:24]:24s} {n:>8,} {upd:>10.0%} {none:>10.0%} {old:>10.0%}  {st}")
