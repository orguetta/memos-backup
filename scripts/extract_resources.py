#!/usr/bin/env python3
"""
Extract binary resources (BLOBs) from a Memos SQLite database.

- Reads rows from the `resource` table
- Writes the `blob` column to files under an output directory
- Uses the original filename when present; otherwise falls back to resource_<id>[.<ext>]
- Designed to be safe:
  * Opens the DB in read-only mode
  * Prevents directory traversal by stripping any path components
  * Avoids overwriting by disambiguating duplicate filenames with the row id
  * Preserves Unicode (Hebrew and others) in filenames

Usage:
  python3 extract_resources.py --db /path/to/memos.db --out assets

Verification:
  - Before:   SELECT count(*) FROM resource WHERE blob IS NOT NULL;
  - After:    number of files in the output directory should match
              and sizes should look consistent (e.g., ls -lh assets)
"""

from __future__ import annotations

import argparse
import mimetypes
import os
import sqlite3
import sys
from typing import Optional


def guess_ext(mime: Optional[str]) -> str:
    """Guess a file extension from a MIME type; return empty string if unknown."""
    if not mime:
        return ""
    # Common overrides where mimetypes can be quirky
    overrides = {
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "image/png": ".png",
        "image/gif": ".gif",
        "image/webp": ".webp",
        "video/mp4": ".mp4",
        "audio/mpeg": ".mp3",
        "text/plain": ".txt",
    }
    if mime in overrides:
        return overrides[mime]
    ext = mimetypes.guess_extension(mime) or ""
    return ext


def safe_filename(name: str) -> str:
    """Return a filename that stays in the target folder while preserving Unicode.

    - Remove any directory components
    - Forbid NUL and normalize weird path separators
    - Keep Hebrew and other Unicode intact
    """
    # Drop any supplied directories
    name = os.path.basename(name)
    # Remove NUL just in case
    name = name.replace("\x00", "")
    # Avoid empty names
    return name or "untitled"


def unique_path(base_dir: str, preferred_name: str, row_id: int) -> str:
    """Return a path that does not overwrite existing files.

    If preferred_name already exists, append -<id> before extension.
    """
    preferred_name = safe_filename(preferred_name)
    candidate = os.path.join(base_dir, preferred_name)
    if not os.path.exists(candidate):
        return candidate

    root, ext = os.path.splitext(preferred_name)
    candidate = os.path.join(base_dir, f"{root}-{row_id}{ext}")
    # In the unlikely event it still exists, keep adding a numeric suffix
    n = 2
    while os.path.exists(candidate):
        candidate = os.path.join(base_dir, f"{root}-{row_id}-{n}{ext}")
        n += 1
    return candidate


def connect_readonly(db_path: str) -> sqlite3.Connection:
    # Open DB read-only when possible
    uri = f"file:{os.path.abspath(db_path)}?mode=ro"
    return sqlite3.connect(uri, uri=True)


def extract(db_path: str, out_dir: str) -> int:
    os.makedirs(out_dir, exist_ok=True)

    conn = connect_readonly(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute(
        """
        SELECT id, filename, blob, type, size
        FROM resource
        WHERE blob IS NOT NULL
        """
    )

    total = 0
    for row in cur:
        rid = row["id"]
        filename = row["filename"]
        blob = row["blob"]
        mime = row["type"]
        declared_size = row["size"]

        if blob is None:
            continue

        # Determine target filename
        if filename and filename.strip():
            target_name = filename.strip()
        else:
            ext = guess_ext(mime)
            target_name = f"resource_{rid}{ext}"

        # Ensure safe and unique path
        target_path = unique_path(out_dir, target_name, rid)

        # Write bytes atomically
        tmp_path = f"{target_path}.part"
        with open(tmp_path, "wb") as f:
            f.write(blob)
        os.replace(tmp_path, target_path)

        # Optional sanity check on size
        try:
            fs_size = os.path.getsize(target_path)
            if declared_size is not None and int(declared_size) != fs_size:
                print(
                    f"[warn] size mismatch for id={rid}: declared={declared_size} bytes, written={fs_size} bytes",
                    file=sys.stderr,
                )
        except OSError:
            pass

        total += 1
        if total % 100 == 0:
            print(f"Extracted {total} files…")

    conn.close()
    return total


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract BLOB resources from a Memos SQLite DB")
    parser.add_argument(
        "--db",
        dest="db",
        default="memos_prod.db",
        help="Path to SQLite database file (default: memos_prod.db)",
    )
    parser.add_argument(
        "--out",
        dest="out",
        default="assets",
        help="Output directory for extracted files (default: assets)",
    )
    args = parser.parse_args()

    try:
        count = extract(args.db, args.out)
    except sqlite3.Error as e:
        print(f"[error] SQLite failure: {e}", file=sys.stderr)
        return 2

    print(f"Done. Extracted {count} file(s) into '{args.out}'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
