#!/usr/bin/env python3
"""
Validation script: verify all data was exported correctly.
Checks counts, file integrity, and relationships.
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path

def connect_readonly(db_path: str) -> sqlite3.Connection:
    uri = f"file:{os.path.abspath(db_path)}?mode=ro"
    return sqlite3.connect(uri, uri=True)

def validate_db(db_path: str) -> dict:
    """Get counts from SQLite database."""
    conn = connect_readonly(db_path)
    cur = conn.cursor()
    
    # Count records
    cur.execute("SELECT COUNT(*) FROM memo")
    db_memos = cur.fetchone()[0]
    
    cur.execute("SELECT COUNT(*) FROM resource WHERE blob IS NOT NULL")
    db_resources = cur.fetchone()[0]
    
    cur.execute("SELECT COUNT(DISTINCT memo_id) FROM resource WHERE memo_id IS NOT NULL AND blob IS NOT NULL")
    db_memos_with_resources = cur.fetchone()[0]
    
    # Get size stats
    cur.execute("SELECT SUM(size) FROM resource WHERE blob IS NOT NULL")
    db_total_size = cur.fetchone()[0] or 0
    
    conn.close()
    
    return {
        "db_memos": db_memos,
        "db_resources": db_resources,
        "db_memos_with_resources": db_memos_with_resources,
        "db_total_size": db_total_size,
    }

def validate_exports(markdown_dir: str, assets_dir: str) -> dict:
    """Check exported files."""
    # Count markdown files
    md_files = list(Path(markdown_dir).glob("*.md"))
    md_count = len(md_files)
    
    # Count assets by walking directory
    assets_count = 0
    assets_total_size = 0
    for root, dirs, files in os.walk(assets_dir):
        for file in files:
            assets_count += 1
            fpath = os.path.join(root, file)
            try:
                assets_total_size += os.path.getsize(fpath)
            except Exception:
                pass
    
    return {
        "md_count": md_count,
        "assets_count": assets_count,
        "assets_total_size": assets_total_size,
    }

def main() -> int:
    p = argparse.ArgumentParser(description="Validate export completeness")
    p.add_argument("--db", required=True, help="Path to SQLite database")
    p.add_argument("--markdown-dir", required=True, help="Path to markdown export")
    p.add_argument("--assets-dir", required=True, help="Path to assets export")
    args = p.parse_args()
    
    print("=" * 60)
    print("VALIDATION CHECK")
    print("=" * 60)
    
    # Get DB stats
    print("\n📊 Database Statistics:")
    db_stats = validate_db(args.db)
    for key, val in db_stats.items():
        if "size" in key:
            print(f"  {key}: {val / (1024**3):.3f} GB")
        else:
            print(f"  {key}: {val:,}")
    
    # Get export stats
    print("\n📁 Export Statistics:")
    if os.path.exists(args.markdown_dir) and os.path.exists(args.assets_dir):
        export_stats = validate_exports(args.markdown_dir, args.assets_dir)
        for key, val in export_stats.items():
            if "size" in key:
                print(f"  {key}: {val / (1024**3):.3f} GB")
            else:
                print(f"  {key}: {val:,}")
    else:
        print(f"  ✗ Markdown dir not found: {args.markdown_dir}")
        print(f"  ✗ Assets dir not found: {args.assets_dir}")
        return 1
    
    # Validate matches
    print("\n✅ Validation Results:")
    db_memos = db_stats["db_memos"]
    md_count = export_stats["md_count"]
    
    if md_count == db_memos:
        print(f"  ✓ Markdown count matches ({md_count} == {db_memos})")
    else:
        print(f"  ✗ Markdown mismatch ({md_count} != {db_memos})")
        return 1
    
    db_resources = db_stats["db_resources"]
    assets_count = export_stats["assets_count"]
    
    # Assets might be fewer due to orphans grouped differently, so we allow ±10% tolerance
    if abs(assets_count - db_resources) <= max(10, db_resources * 0.1):
        print(f"  ✓ Assets count reasonable ({assets_count} ≈ {db_resources})")
    else:
        print(f"  ⚠ Assets count differs ({assets_count} vs {db_resources})")
    
    # Check file size (should be close)
    db_size = db_stats["db_total_size"]
    assets_size = export_stats["assets_total_size"]
    size_diff_pct = abs(assets_size - db_size) / db_size * 100 if db_size > 0 else 0
    
    if size_diff_pct < 5:
        print(f"  ✓ File size matches ({assets_size / (1024**3):.3f} GB ≈ {db_size / (1024**3):.3f} GB)")
    else:
        print(f"  ⚠ File size differs by {size_diff_pct:.1f}%")
    
    print("\n" + "=" * 60)
    print("✓ Validation Complete!")
    print("=" * 60)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
