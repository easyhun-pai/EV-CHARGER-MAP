"""status_logger.py(변화만 모드)가 쌓은 data/status_changes_*.jsonl 분석.

사용: python scripts/analyze_status_changes.py [파일 ...]   (없으면 status_changes_* 전부, 날짜순)
- 시간대별: 응답 건수, 실제 변화 건수, 충전 시작(→3)·종료(3→) 수, statUpdDt 만 갱신된 수(환경부/그 외)
- 충전 시작 반영 지연(nowTsdt → stat=3 처음 보인 poll), 전체·시간대별
- 운영사별 실제 변화 수와 '변화 없이 시각만 갱신' 수
"""
import json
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
    return xs[min(len(xs) - 1, int(len(xs) * p))] if xs else float("nan")


def main():
    paths = sys.argv[1:] or sorted((evapi.ROOT / "data").glob("status_changes_*.jsonl"))
    print("로그:", *paths, sep="\n  ")

    polls = errors = 0
    calls_max = 0
    hour = defaultdict(Counter)          # 'MM-DD HH' -> 지표
    lag_all, lag_by_hour = [], defaultdict(list)
    busi_change, busi_refresh = Counter(), Counter()
    last = {}                            # key -> (stat, nowTsdt)
    seen = set()
    first_t = last_t = None

    for path in paths:
        with open(path, encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                polls += 1
                calls_max = max(calls_max, r.get("calls", 0))
                if "error" in r:
                    errors += 1
                    continue
                t = datetime.fromisoformat(r["t"])
                first_t = first_t or t
                last_t = t
                h = t.strftime("%m-%d %H")
                hc = hour[h]
                hc["poll"] += 1
                hc["total"] += r["total"]
                baseline = polls == 1
                for b, n in r.get("refresh", {}).items():
                    busi_refresh[b] += n
                    hc["refresh_ME" if b == "ME" else "refresh_etc"] += n
                for it in r["items"]:
                    k = (it["statId"], it["chgerId"])
                    seen.add(k)
                    st, now_ts = it.get("stat"), it.get("nowTsdt")
                    prev = last.get(k)
                    last[k] = (st, now_ts)
                    if baseline or prev is None:
                        continue
                    hc["changed"] += 1
                    busi_change[it.get("busiId", "?")] += 1
                    if st == "3" and now_ts and prev[1] != now_ts:
                        hc["start"] += 1
                        s = ts(now_ts)
                        if s:
                            m = (t - s).total_seconds() / 60
                            lag_all.append(m)
                            lag_by_hour[h].append(m)
                    if prev[0] == "3" and st != "3":
                        hc["end"] += 1

    hrs = (last_t - first_t).total_seconds() / 3600
    print(f"\n[호출] poll {polls}회, 오류 {errors}회, API 호출 {calls_max}회, {first_t} ~ {last_t} ({hrs:.1f}시간)")
    print(f"  → 하루 환산 약 {calls_max / hrs * 24:,.0f}회")
    print(f"한 번이라도 나온 충전기: {len(seen):,}대")

    print("\n[시간대별] (응답·변화 등은 시간당 합계, 응답은 poll 평균)")
    print(f"  {'시각':9} {'응답/poll':>9} {'실제변화':>8} {'충전시작':>8} {'충전종료':>8} {'시각만(ME)':>10} {'시각만(기타)':>11} {'시작지연p50':>10} {'p90':>6}")
    for h in sorted(hour):
        c = hour[h]
        lg = lag_by_hour.get(h, [])
        print(f"  {h:9} {c['total'] / c['poll']:9,.0f} {c['changed']:8,} {c['start']:8,} {c['end']:8,} "
              f"{c['refresh_ME']:10,} {c['refresh_etc']:11,} {q(lg, .5):10.1f} {q(lg, .9):6.1f}")

    print(f"\n[충전 시작 반영 지연 전체] n={len(lag_all):,}")
    for p in (0.5, 0.75, 0.9, 0.99):
        print(f"  p{int(p * 100)}: {q(lag_all, p):.1f}분")

    print("\n[운영사별] 실제 변화 / 시각만 갱신 (실제 변화 상위 15)")
    for b, n in busi_change.most_common(15):
        print(f"  {b:4} 변화 {n:8,}  시각만 {busi_refresh.get(b, 0):9,}")


if __name__ == "__main__":
    main()
