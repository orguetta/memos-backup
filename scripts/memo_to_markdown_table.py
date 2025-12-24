#!/usr/bin/env python3
"""
Convert memo table to a comprehensive Markdown table.
Creates a readable Markdown file listing all memos with key info.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import os
import sqlite3
import sys
from typing import Optional

def connect_readonly(db_path: str) -> sqlite3.Connection:
    uri = f"file:{os.path.abspath(db_path)}?mode=ro"
    return sqlite3.connect(uri, uri=True)

def format_ts(ts: Optional[int]) -> str:
    if not ts:
        return ""
    try:
        return dt.datetime.fromtimestamp(int(ts), tz=dt.timezone.utc).strftime("%Y-%m-%d")
    except Exception:
        return str(ts)

def truncate(text: str, max_len: int = 80) -> str:
    """Truncate text to max length, adding ... if needed."""
    text = (text or "").replace("\n", " ").strip()
    if len(text) > max_len:
        return text[:max_len] + "…"
    return text

def main() -> int:
    p = argparse.ArgumentParser(description="Convert memo table to Markdown table")
    p.add_argument("--db", required=True, help="Path to SQLite database")
    p.add_argument("--out", default="memos_table.md", help="Output Markdown file")
    args = p.parse_args()
    
    conn = connect_readonly(args.db)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    # Get memo count first
    cur.execute("SELECT COUNT(*) FROM memo")
    total = cur.fetchone()[0]
    
    # Fetch all memos
    cur.execute("""
        SELECT id, content, created_ts, updated_ts, visibility, creator_id
        FROM memo
        ORDER BY id
    """)
    
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(f"# Memos Table ({total} entries)\n\n")
        f.write("| ID | Content Preview | Created | Updated | Visibility |\n")
        f.write("|---|---|---|---|---|\n")
        
        count = 0
        for row in cur:
            memo_id = row["id"]
            content = truncate(row["content"] or "", 60)
            created = format_ts(row["created_ts"])
            updated = format_ts(row["updated_ts"])
            visibility = row["visibility"] or "N/A"
            
            # Escape pipe characters in content for Markdown table
            content = content.replace("|", "\\|")
            
            f.write(f"| {memo_id} | {content} | {created} | {updated} | {visibility} |\n")
            count += 1
            if count % 500 == 0:
                print(f"Processed {count}/{total} memos…")
    
    conn.close()
    print(f"✓ Memo table exported to {args.out}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
