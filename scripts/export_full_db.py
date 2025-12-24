#!/usr/bin/env python3
"""
Full database export: extract all tables from SQLite to CSV files.
Also generate summary Markdown with statistics and relationships.

Usage (with uv):
  uv run export_full_db.py --db memos_prod.db --out export_full
"""
from __future__ import annotations

import argparse
import csv
import os
import sqlite3
import sys
from typing import Optional


def connect_readonly(db_path: str) -> sqlite3.Connection:
    uri = f"file:{os.path.abspath(db_path)}?mode=ro"
    return sqlite3.connect(uri, uri=True)


def ensure_dir(p: str) -> None:
    os.makedirs(p, exist_ok=True)


def export_table_to_csv(cur: sqlite3.Cursor, table_name: str, out_path: str) -> int:
    """Export a single table to CSV."""
    cur.execute(f"SELECT * FROM {table_name}")
    cols = [d[0] for d in cur.description] if cur.description else []
    rows = cur.fetchall()
    
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        if cols:
            writer.writerow(cols)
        writer.writerows(rows)
    
    return len(rows)


def get_table_stats(cur: sqlite3.Cursor, table_name: str) -> dict:
    """Get basic stats for a table."""
    cur.execute(f"SELECT COUNT(*) FROM {table_name}")
    count = cur.fetchone()[0]
    
    # Try to get size estimate
    cur.execute(f"SELECT page_count * page_size as size FROM pragma_page_count(), pragma_page_size()")
    size_result = cur.fetchone()
    size_bytes = size_result[0] if size_result else 0
    
    return {"table": table_name, "rows": count, "size_bytes": size_bytes}


def export_all_tables(db_path: str, out_root: str) -> dict:
    """Export all tables to CSV files in out_root/csv/."""
    csv_dir = os.path.join(out_root, "csv")
    ensure_dir(csv_dir)
    
    conn = connect_readonly(db_path)
    cur = conn.cursor()
    
    # Get all table names
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [row[0] for row in cur.fetchall()]
    
    stats = {}
    for table_name in tables:
        try:
            csv_path = os.path.join(csv_dir, f"{table_name}.csv")
            count = export_table_to_csv(cur, table_name, csv_path)
            stats[table_name] = count
            print(f"✓ {table_name}: {count} rows → {csv_path}")
        except Exception as e:
            print(f"✗ {table_name}: {e}", file=sys.stderr)
    
    conn.close()
    return stats


def generate_summary(db_path: str, out_root: str, stats: dict) -> None:
    """Generate a summary Markdown file with stats and info."""
    conn = connect_readonly(db_path)
    cur = conn.cursor()
    
    summary_path = os.path.join(out_root, "EXPORT_SUMMARY.md")
    
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write("# Memos Database Export Summary\n\n")
        f.write(f"**Export Date**: {__import__('datetime').datetime.now().isoformat()}\n\n")
        
        # Database info
        f.write("## Database Tables\n\n")
        f.write("| Table | Rows | Purpose |\n")
        f.write("|-------|------|----------|\n")
        
        table_info = {
            "memo": "Main notes/memos content",
            "resource": "Files/BLOBs attached to memos",
            "user": "User accounts",
            "activity": "User activity log",
            "reaction": "Emoji reactions on memos",
            "memo_relation": "Links between memos",
            "memo_organizer": "Memo tags/categories",
            "storage": "Storage usage info",
            "idp": "Identity provider settings",
            "inbox": "Inbox/notifications",
            "migration_history": "Database migration history",
            "system_setting": "System configuration",
            "user_setting": "User preferences",
            "webhook": "Webhook configurations",
        }
        
        for table, count in sorted(stats.items()):
            desc = table_info.get(table, "")
            f.write(f"| `{table}` | {count:,} | {desc} |\n")
        
        # Key statistics
        f.write("\n## Key Statistics\n\n")
        
        cur.execute("SELECT COUNT(*) FROM memo WHERE content IS NOT NULL AND LENGTH(content) > 0")
        memos_with_content = cur.fetchone()[0]
        f.write(f"- **Memos with content**: {memos_with_content:,}\n")
        
        cur.execute("SELECT COUNT(DISTINCT memo_id) FROM resource WHERE memo_id IS NOT NULL")
        memos_with_files = cur.fetchone()[0]
        f.write(f"- **Memos with files**: {memos_with_files:,}\n")
        
        cur.execute("SELECT COUNT(*) FROM resource WHERE blob IS NOT NULL")
        total_blobs = cur.fetchone()[0]
        f.write(f"- **Total file resources**: {total_blobs:,}\n")
        
        cur.execute("SELECT SUM(size) FROM resource WHERE size IS NOT NULL")
        total_size = cur.fetchone()[0]
        if total_size:
            f.write(f"- **Total file size**: {total_size / (1024**3):.2f} GB\n")
        
        cur.execute("SELECT COUNT(DISTINCT creator_id) FROM memo")
        total_users = cur.fetchone()[0]
        f.write(f"- **Users**: {total_users:,}\n")
        
        # File types
        f.write("\n## File Types (Resources)\n\n")
        cur.execute("""
            SELECT type, COUNT(*) as count, ROUND(AVG(size), 0) as avg_size
            FROM resource
            WHERE type IS NOT NULL
            GROUP BY type
            ORDER BY count DESC
            LIMIT 10
        """)
        
        f.write("| MIME Type | Count | Avg Size |\n")
        f.write("|-----------|-------|----------|\n")
        for mime_type, count, avg_size in cur.fetchall():
            f.write(f"| `{mime_type}` | {count} | {avg_size:,.0f} bytes |\n")
        
        # Export info
        f.write("\n## Export Information\n\n")
        f.write("All tables have been exported to CSV format:\n\n")
        f.write("```\nexport_full/\n")
        f.write("  csv/\n")
        for table in sorted(stats.keys()):
            f.write(f"    {table}.csv\n")
        f.write("  EXPORT_SUMMARY.md (this file)\n")
        f.write("```\n\n")
        
        f.write("## How to Use\n\n")
        f.write("- **Re-import to SQLite**: `sqlite3 new.db < export.sql`\n")
        f.write("- **Convert to JSON**: Use any CSV→JSON tool\n")
        f.write("- **Process further**: Load CSV files in Python/Excel/etc.\n")
    
    conn.close()
    print(f"✓ Summary: {summary_path}")


def main() -> int:
    p = argparse.ArgumentParser(description="Export all SQLite tables to CSV + summary")
    p.add_argument("--db", required=True, help="Path to SQLite database")
    p.add_argument("--out", default="export_full", help="Output directory (default: export_full)")
    args = p.parse_args()
    
    try:
        ensure_dir(args.out)
        stats = export_all_tables(args.db, args.out)
        generate_summary(args.db, args.out, stats)
        print(f"\n✓ Done. All tables exported to '{args.out}/csv/'")
        return 0
    except Exception as e:
        print(f"[error] {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
