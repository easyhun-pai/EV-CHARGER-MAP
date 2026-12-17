"""status_logger.py 가 쌓은 data/status_log_*.jsonl 분석.

사용: python scripts/analyze_status_log.py [로그경로]   (없으면 최신 로그)
- 호출/오류/응답 건수
- statUpdDt 가 응답에 나타날 때 얼마나 지난 값인지 (수집 지연)
- 충전 시작(nowTsdt)이 몇 분 뒤에 상태 3 으로 보이는지 (반영 지연)
- 충전기별 statUpdDt 갱신 간격 (운영사별 중앙값)
- 상태(stat) 실제 변화 vs statUpdDt 만 바뀐 경우
"""
import json
import statistics as st
import sys
from collections import Counter, defaultdict
from datetime import datetime

import evapi


def ts(s):
    try:
        return datetime.strptime(s, "%Y%m%d%H%M%S") if s else None
    except ValueError:
        return None


def q(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(len(xs) * p))] if xs else None


def main():
    if len(sys.argv) > 1:
        path = sys.argv[1]
    else:
        path = sorted((evapi.ROOT / "data").glob("status_log_*.jsonl"))[-1]
    print("로그:", path)

    polls = errors = 0
    totals = []
    fresh_lag = []                       # poll 시각 - statUpdDt (분)
    start_lag = []                       # 처음 stat=3 본 poll 시각 - nowTsdt (분)
    last = {}                            # key -> (stat, statUpdDt, nowTsdt)
    upd_times = defaultdict(list)        # key -> 서로 다른 statUpdDt 목록
    busi_of = {}
    stat_changes = Counter()
    refresh_only = 0
    first_t = last_t = None

    with open(path, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            polls += 1
            if "error" in r:
                errors += 1
                continue
            t = datetime.fromisoformat(r["t"])
            first_t = first_t or t
            last_t = t
            totals.append(r["total"])
            for it in r["items"]:
                k = it["statId"] + "-" + it["chgerId"]
                busi_of[k] = it.get("busiId", "?")
                u = ts(it.get("statUpdDt"))
                if u:
                    fresh_lag.append((t - u).total_seconds() / 60)
                cur = (it.get("stat"), it.get("statUpdDt"), it.get("nowTsdt"))
                prev = last.get(k)
                if prev is None or prev[1] != cur[1]:
                    if u:
                        upd_times[k].append(u)
                    if prev is not None:
                        if prev[0] != cur[0]:
                            stat_changes[f"{prev[0]}->{cur[0]}"] += 1
                        else:
                            refresh_only += 1
                # 충전 시작 반영 지연: 새 nowTsdt 로 stat=3 이 처음 보일 때
                if cur[0] == "3" and cur[2] and (prev is None or prev[2] != cur[2]):
                    s = ts(cur[2])
                    if s and prev is not None:   # 첫 poll 은 이미 진행 중이던 것이라 제외
                        start_lag.append((t - s).total_seconds() / 60)
                last[k] = cur

    print(f"\n[호출] poll {polls}회, 오류 {errors}회, 기간 {first_t} ~ {last_t}")
    print(f"응답 건수: 최소 {min(totals)}, 중앙 {st.median(totals):.0f}, 최대 {max(totals)}")
    print(f"3시간 동안 한 번이라도 나온 충전기: {len(last):,}대")

    print("\n[수집 지연] poll 시각 - statUpdDt (분)")
    for p in (0.5, 0.9, 0.99):
        print(f"  p{int(p*100)}: {q(fresh_lag, p):.1f}")

    print(f"\n[충전 시작 반영 지연] nowTsdt 이후 stat=3 으로 처음 보이기까지 (분), n={len(start_lag):,}")
    for p in (0.5, 0.75, 0.9, 0.99):
        print(f"  p{int(p*100)}: {q(start_lag, p):.1f}")

    print(f"\n[변화 종류] stat 실제 변화 {sum(stat_changes.values()):,}건, statUpdDt 만 갱신 {refresh_only:,}건")
    for k, v in stat_changes.most_common(10):
        print(f"  {k}: {v:,}")

    # 운영사별 갱신 간격
    by_busi = defaultdict(list)
    seen_busi = Counter(busi_of.values())
    for k, us in upd_times.items():
        us = sorted(set(us))
        for a, b in zip(us, us[1:]):
            by_busi[busi_of[k]].append((b - a).total_seconds() / 60)
    print("\n[운영사별 statUpdDt 갱신 간격] (등장 충전기 수 상위 15)")
    print(f"  {'busiId':8} {'충전기':>7} {'간격수':>7} {'중앙(분)':>8} {'p90(분)':>8}")
    for b, n in seen_busi.most_common(15):
        xs = by_busi.get(b, [])
        med = f"{st.median(xs):.1f}" if xs else "-"
        p90 = f"{q(xs, 0.9):.1f}" if xs else "-"
        print(f"  {b:8} {n:7,} {len(xs):7,} {med:>8} {p90:>8}")


if __name__ == "__main__":
    main()
