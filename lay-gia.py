#!/usr/bin/env python3
"""Lấy giá OHLC 11 mã từ Entrade / TCBS / VNDirect, lưu vào data/<MA>.json.
- Chạy một lần (cho GitHub Actions): python3 -u lay-gia.py --once
- Chạy vòng lặp + web server cục bộ:   python3 -u lay-gia.py
"""
import http.server
import json
import os
import sys
import threading
import time
import urllib.request

TICKERS = "ACB TCB STB MBB VPB HDB VIC VHM VRE MSN MWG".split()
TIMEOUT_SEC = 5
SLEEP_SEC = 60

os.chdir(os.path.dirname(os.path.abspath(__file__)))


def log(*args):
    print(*args, flush=True)


def get(url: str):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json, text/plain, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as r:
        return json.loads(r.read().decode("utf-8"))


def entrade(t: str):
    to = int(time.time())
    frm = to - 86400 * 260
    url = f"https://services.entrade.com.vn/chart-api/v2/ohlcs/stock?from={frm}&to={to}&symbol={t}&resolution=1D"
    j = get(url)
    ts = j.get("t") or []
    return [
        dict(o=j["o"][i], h=j["h"][i], l=j["l"][i], c=j["c"][i], v=j["v"][i])
        for i in range(len(ts))
    ]


def tcbs(t: str):
    to = int(time.time())
    url = f"https://apipubaws.tcbs.com.vn/stock-insight/v1/stock/bars-long-term?ticker={t}&type=stock&resolution=D&to={to}&countBack=150"
    j = get(url)
    rows = j.get("data") or []
    return [
        dict(o=x["open"], h=x["high"], l=x["low"], c=x["close"], v=x["volume"])
        for x in rows
    ]


def vnd(t: str):
    url = f"https://finfo-api.vndirect.com.vn/v4/stock_prices?sort=date&size=150&q=code:{t}"
    j = get(url)
    rows = j.get("data") or []
    return [
        dict(
            o=x["open"],
            h=x["high"],
            l=x["low"],
            c=x["close"],
            v=x.get("nmVolume") or x.get("volume", 0),
        )
        for x in reversed(rows)
    ]


def refresh():
    t0 = time.time()
    os.makedirs("data", exist_ok=True)
    ok_count = 0

    for t in TICKERS:
        for fn in (entrade, tcbs, vnd):
            try:
                d = fn(t)
                if isinstance(d, list) and len(d) >= 60:
                    out_file = os.path.join("data", f"{t}.json")
                    with open(out_file, "w", encoding="utf-8") as fp:
                        json.dump(d, fp, ensure_ascii=False)
                    log(f"[{time.strftime('%H:%M:%S')}] {t} OK ({fn.__name__}) close={d[-1]['c']}")
                    ok_count += 1
                    break
            except Exception as e:
                log(f"[{time.strftime('%H:%M:%S')}] {t} {fn.__name__} lỗi: {e}")
        else:
            log(f"[{time.strftime('%H:%M:%S')}] {t} KHÔNG lấy được từ nguồn nào")

    elapsed = round(time.time() - t0, 2)
    log(f"Hoàn tất {ok_count}/{len(TICKERS)} mã sau {elapsed}s.")


def loop():
    while True:
        refresh()
        time.sleep(SLEEP_SEC)


class H(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    run_once = ("--once" in sys.argv) or (os.environ.get("GITHUB_ACTIONS") == "true")
    if run_once:
        refresh()
    else:
        threading.Thread(target=loop, daemon=True).start()
        log("Mở trình duyệt: http://localhost:8000/index.html  (Ctrl+C để dừng)")
        http.server.ThreadingHTTPServer(("", 8000), H).serve_forever()
