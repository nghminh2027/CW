#!/usr/bin/env python3
"""Lấy giá THẬT 11 mã từ Entrade / TCBS / VNDirect, lưu vào data/<MA>.json
rồi mở web tại http://localhost:8000/index.html (cập nhật dữ liệu mỗi 60 giây).
Chạy:  python3 lay-gia.py   (đặt cùng thư mục với index.html)"""
import json, os, time, threading, urllib.request, http.server

TICKERS = "ACB TCB STB MBB VPB HDB VIC VHM VRE MSN MWG".split()
os.chdir(os.path.dirname(os.path.abspath(__file__)))

def get(u):
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)

def entrade(t):
    to = int(time.time())
    j = get(f"https://services.entrade.com.vn/chart-api/v2/ohlcs/stock?from={to-86400*260}&to={to}&symbol={t}&resolution=1D")
    return [dict(o=j["o"][i], h=j["h"][i], l=j["l"][i], c=j["c"][i], v=j["v"][i]) for i in range(len(j["t"]))]

def tcbs(t):
    j = get(f"https://apipubaws.tcbs.com.vn/stock-insight/v1/stock/bars-long-term?ticker={t}&type=stock&resolution=D&to={int(time.time())}&countBack=150")
    return [dict(o=x["open"], h=x["high"], l=x["low"], c=x["close"], v=x["volume"]) for x in j["data"]]

def vnd(t):
    j = get(f"https://finfo-api.vndirect.com.vn/v4/stock_prices?sort=date&size=150&q=code:{t}")
    return [dict(o=x["open"], h=x["high"], l=x["low"], c=x["close"], v=x.get("nmVolume") or x.get("volume", 0)) for x in reversed(j["data"])]

def refresh():
    os.makedirs("data", exist_ok=True)
    for t in TICKERS:
        for f in (entrade, tcbs, vnd):
            try:
                d = f(t)
                if len(d) >= 60:
                    with open(f"data/{t}.json", "w") as fp:
                        json.dump(d, fp)
                    print(time.strftime("%H:%M:%S"), t, "OK", f.__name__, d[-1]["c"])
                    break
            except Exception as e:
                print(t, f.__name__, "lỗi:", e)
        else:
            print(t, "KHÔNG lấy được từ nguồn nào")

def loop():
    while True:
        refresh()
        time.sleep(60)

class H(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()
    def log_message(self, *a):
        pass

if __name__ == "__main__":
    threading.Thread(target=loop, daemon=True).start()
    print("Mở trình duyệt: http://localhost:8000/index.html  (Ctrl+C để dừng)")
    http.server.ThreadingHTTPServer(("", 8000), H).serve_forever()
import sys

if __name__ == "__main__":
    if "--once" in sys.argv:
        refresh()
    else:
        threading.Thread(target=loop, daemon=True).start()
        print("Mở trình duyệt: http://localhost:8000/index.html  (Ctrl+C để dừng)")
        http.server.ThreadingHTTPServer(("", 8000), H).serve_forever()
