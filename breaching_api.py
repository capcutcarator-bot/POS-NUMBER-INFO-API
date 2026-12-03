#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════╗
║   BREACHING API SERVER v1.0                         ║
║   GET /search?q=QUERY                               ║
║   Developer: @Shuvobhai                             ║
╚══════════════════════════════════════════════════════╝
"""

import json, urllib.request, urllib.error
import sys, os, time
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

# ─── ANSI ──────────────────────────────────────────
R="\033[0m"; B="\033[1m"; CY="\033[96m"; GR="\033[92m"
YL="\033[93m"; RD="\033[91m"; DM="\033[2m"

# ─── CONFIG ────────────────────────────────────────
HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", 8080))  # Render/Railway auto-set
DEVELOPER   = "@Shuvobhai"
API_VERSION = "1.0"
API_NAME    = "BREACHING API"

TURSO_URL   = "libsql://data-sbi-asraful.aws-ap-northeast-1.turso.io"
TURSO_TOKEN = "eyJhbGciOiJFZERTQSIsInR5cCI6IkpXVCJ9.eyJhIjoicnciLCJpYXQiOjE3OTYyNzkzOTQsImlkIjoiMDFhMjNhOTAtZmQwMS03ODM2LWJiMjQtMWRhNjRhOTIxMzA5Iiwia2lkIjoiSHZuR3FheVRscmtSQWZfbFQyaGM4aXUtNDBhZzJmMzJ2R1BCRFNlaUxqbyIsInJpZCI6ImQzZGQ3MGQ5LTNiZTMtNGEwZS1hNDFlLTMzYTljM2IzZDc2MSJ9.ttiFMJToTaeKRKVOH1LDESRXPYTLnRghOrZzpsVGdHkdeF5O31KExo8f7qsKCHgpCeuQtVzX9ScgDrSXueQ9Ag"
TURSO_API   = TURSO_URL.replace("libsql://", "https://") + "/v2/pipeline"

# ─── TABLE CACHE ───────────────────────────────────
_table_cache    = []
_col_cache      = {}
_cache_time     = 0
CACHE_TTL       = 300  # 5 min

# ─── TURSO HTTP ────────────────────────────────────
def _arg(v):
    if v is None:            return {"type": "null"}
    if isinstance(v, bool):  return {"type": "integer", "value": str(int(v))}
    if isinstance(v, int):   return {"type": "integer", "value": str(v)}
    if isinstance(v, float): return {"type": "float",   "value": str(v)}
    return {"type": "text", "value": str(v)}

def db_query(sql, args=[]):
    payload = json.dumps({"requests": [
        {"type": "execute", "stmt": {
            "sql": sql,
            "args": [_arg(a) for a in args]
        }},
        {"type": "close"}
    ]}).encode()
    req = urllib.request.Request(
        TURSO_API, data=payload,
        headers={
            "Authorization": f"Bearer {TURSO_TOKEN}",
            "Content-Type":  "application/json",
            "Accept":        "application/json",
        }, method="POST"
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode())

def parse_resp(resp):
    if not resp: return [], []
    res = resp.get("results", [{}])[0]
    if res.get("type") == "error":
        return [], []
    rs   = res.get("response", {}).get("result", {})
    cols = [c["name"] for c in rs.get("cols", [])]
    rows = []
    for row in rs.get("rows", []):
        r = {}
        for i, cell in enumerate(row):
            k    = cols[i] if i < len(cols) else f"col{i}"
            r[k] = None if cell.get("type") == "null" else cell.get("value")
        rows.append(r)
    return cols, rows

# ─── TABLE + COL CACHE ─────────────────────────────
def get_tables():
    global _table_cache, _cache_time
    if _table_cache and (time.time() - _cache_time) < CACHE_TTL:
        return _table_cache
    _, rows = parse_resp(db_query(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ))
    _table_cache = [r["name"] for r in rows if r.get("name")]
    _cache_time  = time.time()
    return _table_cache

def get_cols(table):
    if table in _col_cache:
        return _col_cache[table]
    cols, _ = parse_resp(db_query(f'SELECT * FROM "{table}" LIMIT 0'))
    _col_cache[table] = cols
    return cols

# ─── SEARCH ENGINE ─────────────────────────────────
def search_db(query_str: str, limit: int = 50):
    tables  = get_tables()
    results = []
    matched_tables = 0

    for table in tables:
        cols = get_cols(table)
        if not cols:
            continue

        where = " OR ".join([f'CAST("{c}" AS TEXT) LIKE ?' for c in cols])
        args  = [f"%{query_str}%"] * len(cols)
        sql   = f'SELECT * FROM "{table}" WHERE {where} LIMIT ?'
        args.append(limit)

        try:
            _, rows = parse_resp(db_query(sql, args))
        except Exception:
            continue

        if rows:
            matched_tables += 1
            for row in rows:
                # clean meta cols, find hit cols
                clean    = {k: v for k, v in row.items() if not k.startswith("_id")}
                hit_cols = [c for c in cols
                            if row.get(c) and query_str.lower() in str(row[c]).lower()]
                results.append({
                    "table":        table,
                    "matched_cols": hit_cols,
                    "data":         clean
                })

    return results, matched_tables, len(tables)

# ─── RESPONSE BUILDER ──────────────────────────────
def ok(results, query_str, elapsed, matched_tables, total_tables):
    return {
        "api":       API_NAME,
        "version":   API_VERSION,
        "developer": DEVELOPER,
        "status":    "success",
        "query":     query_str,
        "meta": {
            "total_results":   len(results),
            "tables_scanned":  total_tables,
            "tables_matched":  matched_tables,
            "elapsed_ms":      round(elapsed * 1000, 2)
        },
        "results": results
    }

def err(msg, code=400):
    return {
        "api":       API_NAME,
        "version":   API_VERSION,
        "developer": DEVELOPER,
        "status":    "error",
        "code":      code,
        "message":   msg
    }, code

def not_found_resp(path):
    return {
        "api":       API_NAME,
        "version":   API_VERSION,
        "developer": DEVELOPER,
        "status":    "error",
        "code":      404,
        "message":   f"Endpoint '{path}' not found",
        "endpoints": {
            "GET /search?q=QUERY":          "Search all tables",
            "GET /search?q=QUERY&limit=N":  "Search with row limit (default 50)",
            "GET /tables":                  "List all tables with row counts",
            "GET /health":                  "API health check"
        }
    }, 404

# ─── HANDLER ───────────────────────────────────────
class Handler(BaseHTTPRequestHandler):

    def log_message(self, fmt, *args):
        ts = time.strftime("%H:%M:%S")
        print(f"  {DM}[{ts}]{R} {CY}{self.address_string()}{R} {fmt % args}")

    def send_json(self, data, code=200):
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type",   "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("X-Developer",    DEVELOPER)
        self.send_header("X-API-Version",  API_VERSION)
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin",  "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path   = parsed.path.rstrip("/")
        params = parse_qs(parsed.query)

        # ── GET /health ──────────────────────────
        if path == "/health":
            self.send_json({
                "api":       API_NAME,
                "version":   API_VERSION,
                "developer": DEVELOPER,
                "status":    "ok",
                "db":        TURSO_URL.split("//")[1],
                "uptime_s":  round(time.time() - START_TIME, 1)
            })
            return

        # ── GET /tables ──────────────────────────
        if path == "/tables":
            try:
                tables  = get_tables()
                tbl_out = []
                for t in tables:
                    try:
                        _, rows = parse_resp(db_query(
                            f'SELECT COUNT(*) as cnt FROM "{t}"'
                        ))
                        cnt = int(rows[0]["cnt"]) if rows else 0
                    except Exception:
                        cnt = -1
                    tbl_out.append({"table": t, "rows": cnt})

                self.send_json({
                    "api":       API_NAME,
                    "version":   API_VERSION,
                    "developer": DEVELOPER,
                    "status":    "success",
                    "total":     len(tbl_out),
                    "tables":    tbl_out
                })
            except Exception as e:
                data, code = err(str(e), 500)
                self.send_json(data, code)
            return

        # ── GET /search?q=... ────────────────────
        if path == "/search":
            q_list = params.get("q", params.get("query", []))
            if not q_list or not q_list[0].strip():
                data, code = err("Missing query. Use: /search?q=GIIB_000179")
                self.send_json(data, code)
                return

            query_str = q_list[0].strip()

            limit_list = params.get("limit", ["50"])
            try:    limit = min(int(limit_list[0]), 500)
            except: limit = 50

            t0 = time.time()
            try:
                results, matched_tables, total_tables = search_db(query_str, limit)
                elapsed = time.time() - t0
                self.send_json(ok(results, query_str, elapsed,
                                  matched_tables, total_tables))
            except Exception as e:
                data, code = err(f"DB error: {str(e)}", 500)
                self.send_json(data, code)
            return

        # ── 404 ──────────────────────────────────
        data, code = not_found_resp(path)
        self.send_json(data, code)


# ─── MAIN ──────────────────────────────────────────
START_TIME = time.time()

def main():
    os.system("clear")
    print(f"{CY}{B}")
    print("╔══════════════════════════════════════════════════════╗")
    print("║   BREACHING API SERVER v1.0                         ║")
    print("║   Developer: @Shuvobhai                             ║")
    print("╚══════════════════════════════════════════════════════╝")
    print(f"{R}")
    print(f"  {GR}DB   {R}: {DM}{TURSO_URL.split('//')[1]}{R}")
    print(f"  {GR}Host {R}: {B}http://{HOST}:{PORT}{R}")
    print()
    print(f"  {YL}ENDPOINTS:{R}")
    print(f"  {CY}GET{R}  /search?q=GIIB_000179")
    print(f"  {CY}GET{R}  /search?q=QUERY&limit=100")
    print(f"  {CY}GET{R}  /tables")
    print(f"  {CY}GET{R}  /health")
    print()

    # warm up table cache
    print(f"  {DM}Warming cache...{R}", end=" ", flush=True)
    try:
        tables = get_tables()
        print(f"{GR}{len(tables)} tables loaded ✓{R}")
    except Exception as e:
        print(f"{RD}Cache failed: {e}{R}")

    print(f"\n  {GR}{B}Server running on port {PORT} ─ Ctrl+C to stop{R}\n")
    print(f"  {DM}{'─'*52}{R}")

    server = HTTPServer((HOST, PORT), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print(f"\n\n  {YL}Server stopped.{R}\n")
        server.server_close()

if __name__ == "__main__":
    main()
