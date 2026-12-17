"""전국 충전기 전체 목록(getChargerInfo)을 받아 data/snapshot_YYYYMMDD_HHMM.json 으로 저장."""
import json
import sys
import time
from datetime import datetime

import evapi

ROWS = 9999


def main():
    first = evapi.call("getChargerInfo", pageNo=1, numOfRows=ROWS)
    total = int(first["totalCount"])
    pages = (total + ROWS - 1) // ROWS
    rows = evapi.items(first)
    print(f"totalCount={total} pages={pages}", flush=True)
    for p in range(2, pages + 1):
        t = time.time()
        rows += evapi.items(evapi.call("getChargerInfo", pageNo=p, numOfRows=ROWS))
        print(f"page {p}/{pages} rows={len(rows)} {time.time() - t:.1f}s", flush=True)
    out = evapi.ROOT / "data" / f"snapshot_{datetime.now():%Y%m%d_%H%M}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"fetched_at": datetime.now().isoformat(), "totalCount": total, "items": rows},
                              ensure_ascii=False), encoding="utf-8")
    print(f"saved {out} ({len(rows)} rows, calls={pages})")
    if len(rows) != total:
        print("WARNING: row count != totalCount", file=sys.stderr)


if __name__ == "__main__":
    main()
