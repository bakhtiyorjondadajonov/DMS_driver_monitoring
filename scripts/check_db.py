#!/usr/bin/env python3
"""Quick check of what's in the DMS database."""

import sqlite3

conn = sqlite3.connect("data/dms.db")

tables = ["users", "sessions", "events", "minute_aggregations", "permits",
          "user_embeddings", "evidence_clips", "tokens", "fcm_devices"]

print("DMS Database Contents:")
print("=" * 40)
for table in tables:
    try:
        count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  {table}: {count} rows")
    except Exception as e:
        print(f"  {table}: {e}")

# Show recent sessions
print("\nRecent Sessions:")
try:
    rows = conn.execute(
        "SELECT session_id, started_at, ended_at, status, total_duration_s "
        "FROM sessions ORDER BY started_at DESC LIMIT 5"
    ).fetchall()
    for row in rows:
        sid, start, end, status, dur = row
        dur_str = f"{dur:.0f}s" if dur else "active"
        print(f"  {sid[:8]}... status={status} duration={dur_str}")
except Exception:
    print("  (no sessions table)")

conn.close()
