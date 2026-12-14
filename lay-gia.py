#!/usr/bin/env python3
"""Lấy dữ liệu OHLC 11 mã cổ phiếu cơ sở từ Entrade / TCBS / VNDirect, lưu vào data/<MA>.json.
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

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)


def log(*args):
    print(*args, flush=True)


def get_json(url: str):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Origin": "https://banggia.dnse.com.vn",
            "Referer": "https://banggia.dnse.com.vn/",
        },
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw)


def entrade(ticker: str):
    to_ts = int(time.time())
    from_ts = to_ts - 86400 * 260
    url = (
        f"https://services.entrade.com.vn/chart-api/v2/ohlcs/stock"
        f"?from={from_ts}&to={to_ts}&symbol={ticker}&resolution=1D"
    )
    data = get_json(url)
    ts_list = data.get("t") or []
    o_list = data.get("o") or []
    h_list = data.get("h") or []
    l_list = data.get("l") or []
    c_list = data.get("c") or []
    v_list = data.get("v") or []
    n = min(len(ts_list), len(o_list), len(h_list), len(l_list), len(c_list), len(v_list))
    return [
        {
            "t": ts_list[i],
            "o": o_list[i],
            "h": h_list[i],
            "l": l_list[i],
            "c": c_list[i],
            "v": v_list[i],
        }
        for i in range(n)
    ]


def tcbs(ticker: str):
    to_ts = int(time.time())
    url = (
        f"https://apipubaws.tcbs.com.vn/stock-insight/v1/stock/bars-long-term"
        f"?ticker={ticker}&type=stock&resolution=D&to={to_ts}&countBack=150"
    )
    data = get_json(url)
    rows = data.get("data") or []
    return [
        {
            "o": row["open"],
            "h": row["high"],
            "l": row["low"],
            "c": row["close"],
            "v": row.get("volume", 0),
        }
        for row in rows
    ]


def vnd(ticker: str):
    url = f"https://finfo-api.vndirect.com.vn/v4/stock_prices?sort=date&size=150&q=code:{ticker}"
    data = get_json(url)
    rows = data.get("data") or []
    return [
        {
            "o": row["open"],
            "h": row["high"],
            "l": row["low"],
            "c": row["close"],
            "v": row.get("nmVolume") if row.get("nmVolume") is not None else row.get("volume", 0),
        }
        for row in reversed(rows)
    ]


def refresh():
    start_ts = time.time()
    os.makedirs("data", exist_ok=True)
    ok_count = 0

    for ticker in TICKERS:
        fetched = None
        source_name = None
        for fn in (entrade, tcbs, vnd):
            try:
                rows = fn(ticker)
                if isinstance(rows, list) and len(rows) >= 20:
                    fetched = rows
                    source_name = fn.__name__
                    break
            except Exception as exc:
                log(f"[{time.strftime('%H:%M:%S')}] {ticker} {fn.__name__} lỗi: {exc}")

        out_path = os.path.join("data", f"{ticker}.json")
        if fetched:
            with open(out_path, "w", encoding="utf-8") as fp:
                json.dump(fetched, fp, ensure_ascii=False)
            log(f"[{time.strftime('%H:%M:%S')}] {ticker} OK ({source_name}) rows={len(fetched)} close={fetched[-1]['c']}")
            ok_count += 1
        elif os.path.exists(out_path):
            log(f"[{time.strftime('%H:%M:%S')}] {ticker} giữ nguyên file cũ ({out_path})")
        else:
            log(f"[{time.strftime('%H:%M:%S')}] {ticker} KHÔNG lấy được từ nguồn nào")

    elapsed = round(time.time() - start_ts, 2)
    log(f"Hoàn tất {ok_count}/{len(TICKERS)} mã sau {elapsed}s.")


def loop():
    while True:
        refresh()
        time.sleep(SLEEP_SEC)


class StaticHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    run_once = ("--once" in sys.argv) or (os.environ.get("GITHUB_ACTIONS") == "true")
    if run_once:
        refresh()
    else:
        threading.Thread(target=loop, daemon=True).start()
        log("Mở trình duyệt: http://localhost:8000/index-chungquyen.html  (Ctrl+C để dừng)")
        http.server.ThreadingHTTPServer(("", 8000), StaticHandler).serve_forever()
