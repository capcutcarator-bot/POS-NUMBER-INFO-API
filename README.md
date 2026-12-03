# BREACHING API v1.0
**Developer: @Shuvobhai**

Fast DB search API — Turso/libSQL backend, zero pip dependencies.

---

## Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/search?q=QUERY` | Search all tables |
| GET | `/search?q=QUERY&limit=N` | Search with row limit (max 500) |
| GET | `/tables` | List all tables + row counts |
| GET | `/health` | Health check + uptime |

---

## Example Response

```json
{
  "api": "BREACHING API",
  "version": "1.0",
  "developer": "@Shuvobhai",
  "status": "success",
  "query": "GIIB_000179",
  "meta": {
    "total_results": 1,
    "tables_scanned": 3,
    "tables_matched": 1,
    "elapsed_ms": 198.4
  },
  "results": [
    {
      "table": "json_policy_details",
      "matched_cols": ["policy_id"],
      "data": {
        "policy_id": "GIIB_000179",
        "policy_name": "Some Policy",
        "policy_type": "Group"
      }
    }
  ]
}
```

---

## Deploy

### Render (Free)
1. GitHub এ repo বানাও
2. এই files push করো:
   - `breaching_api.py`
   - `requirements.txt`
   - `Procfile`
   - `runtime.txt`
3. Render → New Web Service → repo connect
4. Build Command: `pip install -r requirements.txt`
5. Start Command: `python breaching_api.py`
6. Environment: `PORT` auto-set হবে

### Railway
1. Repo connect
2. Auto-detect করবে `Procfile`
3. Deploy

### VPS / Local
```bash
pip install -r requirements.txt
python breaching_api.py
```

---

## Environment Variables (Optional)
নিজের PORT সেট করতে চাইলে `breaching_api.py` এর উপরে:
```
PORT = int(os.environ.get("PORT", 8080))
```

---

## Tech
- Python 3.8+ stdlib only (`http.server`, `urllib`, `json`)
- Turso HTTP v2 Pipeline API
- In-memory table cache (5 min TTL)
- CORS enabled
- Zero npm, zero pip (except optional gunicorn)
