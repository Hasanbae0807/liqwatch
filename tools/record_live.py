#!/usr/bin/env python3
"""Record real Velocity Data API liquidation pages for replay mode.

Usage: python3 tools/record_live.py [pages]
Writes data/replay-live.json in the API's own envelope shape, with a
`_recorded_at` provenance stamp. Read-only GETs; no API key.
"""

import json
import os
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from liqwatch.ingest import fetch_json  # noqa: E402

BASE = "https://data.velocity.exchange/stats/liquidations"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "data", "replay-live.json")


def main():
    pages = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    url = BASE
    all_records = []
    stats = None
    for i in range(pages):
        payload = fetch_json(url)
        stats = payload.get("stats", stats)
        recs = payload.get("records", [])
        all_records.extend(recs)
        print(f"page {i}: {len(recs)} records")
        cursor = (payload.get("meta") or {}).get("nextPage")
        if not cursor or not recs:
            break
        url = BASE + "?page=" + urllib.parse.quote(cursor)
    envelope = {
        "_recorded_at": int(time.time()),
        "_source": BASE,
        "success": True,
        "stats": stats,
        "records": all_records,
    }
    with open(OUT, "w") as fh:
        json.dump(envelope, fh)
    print(f"wrote {len(all_records)} records -> {OUT}")


if __name__ == "__main__":
    main()
