#!/usr/bin/env python3
"""
Export Memos notes to Markdown and binary resources (BLOBs) to an assets folder,
while preserving links between Markdown and files.

Key features:
- Opens the SQLite DB in read-only mode
- Exports each memo as a Markdown file with YAML front matter (UTF-8)
- Extracts resources from `resource.blob` to an assets folder
- Rewrites links in memo content from "/file/<name>" to a relative path next to the Markdown
- Keeps Hebrew/Unicode intact and avoids path traversal
- Does not overwrite existing files (adds -<id> suffix on collisions)

Usage with uv (recommended):
  uv run export_memos.py --db /path/to/memos_prod.db --out export

Result:
  export/
    markdown/
      2023-09-01_12-30-45-id123-first-lines.md
      ...
    assets/
      123/ file_a.jpg
      123/ file_b.png
      orphans/ id9876.png

"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sqlite3
import sys
from typing import Optional, Iterable, Dict

# --------------------------- helpers ---------------------------

def connect_readonly(db_path: str) -> sqlite3.Connection:
    uri = f"file:{os.path.abspath(db_path)}?mode=ro"
    return sqlite3.connect(uri, uri=True)


def safe_filename(name: str) -> str:
    name = os.path.basename(name or "")
    name = name.replace("\x00", "")
    return name or "untitled"


def slugify(text: str, max_len: int = 60) -> str:
    text = (text or "").strip()
    if not text:
        return "memo"
    # Take the first non-empty line
    first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "memo")
    # Drop leading Markdown markers like #, -, *
    first = re.sub(r"^[#>*`\-\s]+", "", first)
    # Normalize spaces and punctuation to dashes
    slug = re.sub(r"[^\w\-\u0590-\u05FF]+", "-", first, flags=re.UNICODE)  # allow Hebrew range
    slug = re.sub(r"-+", "-", slug).strip("-")
    if not slug:
        slug = "memo"
    if len(slug) > max_len:
        slug = slug[:max_len].rstrip("-")
    return slug


def format_ts(ts: Optional[int]) -> str:
    if ts is None:
        return ""
    try:
        # Use timezone-aware UTC to avoid deprecation warnings
        return dt.datetime.fromtimestamp(int(ts), tz=dt.timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")
    except Exception:
        return str(ts)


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


# --------------------------- db utils ---------------------------

def table_columns(cur: sqlite3.Cursor, table: str) -> set[str]:
    cur.execute(f"PRAGMA table_info({table})")
    return {row[1] for row in cur.fetchall()}  # cid, name, type, notnull, dflt, pk


# --------------------------- export ---------------------------

def rewrite_links(content: str, assets_rel_prefix: str) -> str:
    """Rewrite /file/<path> links to a relative path under assets_rel_prefix.

    Supports both ![]() and []() forms. Does not touch absolute URLs or other schemes.
    """
    if not content:
        return content

    def repl(m: re.Match) -> str:
        inner = m.group(1)
        # Extract only basename to avoid leaking any directory structure
        base = safe_filename(os.path.basename(inner))
        return f"({assets_rel_prefix}{base})"

    # Replace occurrences of /file/<...>
    pattern = re.compile(r"\((?:/file/)([^)]+)\)")
    return pattern.sub(repl, content)


def export_assets_for_memo(cur: sqlite3.Cursor, memo_id: int, assets_dir_for_memo: str) -> list[str]:
    ensure_dir(assets_dir_for_memo)
    exported = []
    cur.execute(
        """
        SELECT id, filename, blob, type, size
        FROM resource
        WHERE memo_id = ? AND blob IS NOT NULL
        """,
        (memo_id,),
    )
    for row in cur:
        rid = row[0]
        filename = row[1]
        blob = row[2]
        mime = row[3]
        if blob is None:
            continue
        if not filename:
            filename = f"resource_{rid}{guess_ext(mime)}"
        out_path = unique_path(assets_dir_for_memo, filename, rid)
        tmp_path = out_path + ".part"
        with open(tmp_path, "wb") as f:
            f.write(blob)
        os.replace(tmp_path, out_path)
        exported.append(os.path.basename(out_path))
    return exported


def export_orphan_assets(cur: sqlite3.Cursor, orphans_dir: str) -> int:
    ensure_dir(orphans_dir)
    cur.execute(
        """
        SELECT id, filename, blob, type
        FROM resource
        WHERE (memo_id IS NULL OR memo_id = '') AND blob IS NOT NULL
        """
    )
    count = 0
    for rid, filename, blob, mime in cur:
        if blob is None:
            continue
        if not filename:
            filename = f"resource_{rid}{guess_ext(mime)}"
        out_path = unique_path(orphans_dir, filename, rid)
        tmp_path = out_path + ".part"
        with open(tmp_path, "wb") as f:
            f.write(blob)
        os.replace(tmp_path, out_path)
        count += 1
        if count % 100 == 0:
            print(f"  Orphans extracted: {count}")
    return count


def export_all(db_path: str, out_root: str, markdown_subdir: str, assets_subdir: str, rewrite: bool) -> None:
    ensure_dir(out_root)
    md_dir = os.path.join(out_root, markdown_subdir)
    assets_root = os.path.join(out_root, assets_subdir)
    ensure_dir(md_dir)
    ensure_dir(assets_root)

    conn = connect_readonly(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    memo_cols = table_columns(cur, "memo")

    # Pick common columns if present
    sel_cols = [c for c in ("id", "content", "created_ts", "updated_ts", "visibility") if c in memo_cols]
    if not sel_cols:
        raise RuntimeError("No expected columns found in 'memo' table; cannot proceed.")

    cur.execute(f"SELECT {', '.join(sel_cols)} FROM memo ORDER BY id")

    total = 0
    for row in cur:
        rowd: Dict[str, object] = {k: row[k] for k in sel_cols}
        memo_id = int(rowd.get("id", 0) or 0)
        content = (rowd.get("content") or "")
        created_ts = rowd.get("created_ts")
        updated_ts = rowd.get("updated_ts")
        visibility = rowd.get("visibility")

        created_part = format_ts(created_ts)
        slug = slugify(content)
        md_name = f"{created_part}-id{memo_id}-{slug}.md" if created_part else f"id{memo_id}-{slug}.md"
        md_path = unique_path(md_dir, md_name, memo_id)

        # Export assets for this memo
        memo_assets_dir = os.path.join(assets_root, str(memo_id))
        assets_rel_prefix = os.path.relpath(memo_assets_dir, os.path.dirname(md_path)) + "/"
        exported_assets = export_assets_for_memo(cur, memo_id, memo_assets_dir)

        # Optionally rewrite links in content to point to assets/<memo_id>/
        final_content = rewrite_links(content, assets_rel_prefix) if rewrite else content

        # YAML front matter
        fm_lines = ["---"]
        fm_lines.append(f"id: {memo_id}")
        if created_part:
            fm_lines.append(f"created: {created_part}")
        if updated_ts is not None:
            fm_lines.append(f"updated_raw: {updated_ts}")
        if visibility is not None:
            fm_lines.append(f"visibility: {visibility}")
        if exported_assets:
            fm_lines.append("assets:")
            for name in exported_assets:
                fm_lines.append(f"  - {name}")
        fm_lines.append("---\n")

        ensure_dir(os.path.dirname(md_path))
        with open(md_path + ".part", "w", encoding="utf-8") as f:
            f.write("\n".join(fm_lines))
            f.write(final_content)
        os.replace(md_path + ".part", md_path)

        total += 1
        if total % 100 == 0:
            print(f"Exported {total} memos…")

    # Orphans (resources with no memo_id)
    orphans_count = export_orphan_assets(cur, os.path.join(assets_root, "orphans"))

    conn.close()

    print(f"Done. Exported {total} memo(s). Orphan resources: {orphans_count}.")


# --------------------------- cli ---------------------------

def main() -> int:
    p = argparse.ArgumentParser(description="Export Memos DB to Markdown + assets, preserving links")
    p.add_argument("--db", required=True, help="Path to memos SQLite DB (e.g., memos_prod.db)")
    p.add_argument("--out", default="export", help="Output root directory (default: export)")
    p.add_argument("--markdown-subdir", default="markdown", help="Markdown folder name (default: markdown)")
    p.add_argument("--assets-subdir", default="assets", help="Assets folder name (default: assets)")
    p.add_argument("--no-rewrite", action="store_true", help="Do NOT rewrite /file/ links in content")
    args = p.parse_args()

    try:
        export_all(
            db_path=args.db,
            out_root=args.out,
            markdown_subdir=args.markdown_subdir,
            assets_subdir=args.assets_subdir,
            rewrite=(not args.no_rewrite),
        )
    except sqlite3.Error as e:
        print(f"[error] SQLite: {e}", file=sys.stderr)
        return 2
    except Exception as e:
        print(f"[error] {e}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
