#!/usr/bin/env python3
"""
Extract resource BLOBs directly from SQLite database to disk.
This ensures files are binary-perfect (not corrupted via CSV).

Usage (with uv):
  uv run extract_resources_from_db.py --db memos_prod.db --out assets_clean
"""
from __future__ import annotations

import argparse
import mimetypes
import os
import sqlite3
import sys
from typing import Optional

def connect_readonly(db_path: str) -> sqlite3.Connection:
    uri = f"file:{os.path.abspath(db_path)}?mode=ro"
    return sqlite3.connect(uri, uri=True)

def safe_filename(name: str) -> str:
    name = os.path.basename(name or "")
    name = name.replace("\x00", "")
    return name or "untitled"

def guess_ext(mime: Optional[str]) -> str:
    if not mime:
        return ""
    mapping = {
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "image/png": ".png",
        "image/gif": ".gif",
        "image/webp": ".webp",
        "video/mp4": ".mp4",
        "audio/mpeg": ".mp3",
        "text/plain": ".txt",
        "application/pdf": ".pdf",
        "image/tiff": ".tiff",
    }
    return mapping.get(mime, "")

def unique_path(base_dir: str, preferred_name: str, row_id: int) -> str:
    preferred_name = safe_filename(preferred_name)
    path = os.path.join(base_dir, preferred_name)
    if not os.path.exists(path):
        return path
    root, ext = os.path.splitext(preferred_name)
    n = 1
    while True:
        cand = os.path.join(base_dir, f"{root}-{row_id}-{n}{ext}")
        if not os.path.exists(cand):
            return cand
        n += 1

def ensure_dir(p: str) -> None:
    os.makedirs(p, exist_ok=True)

def main() -> int:
    p = argparse.ArgumentParser(description="Extract resource BLOBs from SQLite to disk")
    p.add_argument("--db", required=True, help="Path to SQLite database")
    p.add_argument("--out", default="assets_clean", help="Output directory")
    args = p.parse_args()
    
    ensure_dir(args.out)
    
    conn = connect_readonly(args.db)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    
    # Get total count first
    cur.execute("SELECT COUNT(*) FROM resource WHERE blob IS NOT NULL")
    total = cur.fetchone()[0]
    print(f"Extracting {total} resources…")
    
    cur.execute("""
        SELECT id, filename, blob, type, size, memo_id
        FROM resource
        WHERE blob IS NOT NULL
        ORDER BY id
    """)
    
    count = 0
    orphans = 0
    memos_with_resources = {}
    
    for row in cur:
        rid = row["id"]
        filename = row["filename"]
        blob = row["blob"]
        mime = row["type"]
        memo_id = row["memo_id"]
        
        if blob is None:
            continue
        
        # Determine directory
        if memo_id and memo_id > 0:
            target_dir = os.path.join(args.out, "by_memo", str(memo_id))
            if memo_id not in memos_with_resources:
                memos_with_resources[memo_id] = 0
            memos_with_resources[memo_id] += 1
        else:
            target_dir = os.path.join(args.out, "orphans")
            orphans += 1
        
        ensure_dir(target_dir)
        
        # Generate filename
        if not filename:
            ext = guess_ext(mime)
            filename = f"resource_{rid}{ext}"
        
        out_path = unique_path(target_dir, filename, rid)
        tmp_path = out_path + ".part"
        
        try:
            with open(tmp_path, "wb") as f:
                f.write(blob)
            os.replace(tmp_path, out_path)
        except Exception as e:
            print(f"[error] Failed to write id={rid}: {e}", file=sys.stderr)
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass
            continue
        
        count += 1
        if count % 200 == 0:
            print(f"  Extracted: {count}/{total}…")
    
    conn.close()
    
    print(f"\n✓ Done!")
    print(f"  Total resources: {count}")
    print(f"  Orphans (no memo_id): {orphans}")
    print(f"  Memos with resources: {len(memos_with_resources)}")
    print(f"  Saved to: {args.out}/")
    
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
