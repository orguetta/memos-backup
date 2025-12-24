#!/usr/bin/env python3
"""
Export Memos from CSV dumps (memo.csv + resource.csv) to Markdown + assets, preserving links.

This script is useful when you don't have access to the original SQLite file with BLOBs,
but you do have CSV dumps including a `blob` column in `resource.csv`.

It will:
- Read memo.csv for notes and metadata
- Read resource.csv, write each BLOB to disk under assets/<memo_id>/ (or assets/orphans/)
- Rewrite /file/<name> links in memo content to point to the exact exported filenames
- Preserve Unicode (Hebrew, etc.) in filenames and content

Usage (with uv):
  uv run export_from_csv.py --csv-dir memos/data --out export_csv

Requirements:
- Standard library only
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import os
import re
import sys
from typing import Dict, Optional, Tuple

# --------------------------- helpers ---------------------------

def ensure_dir(p: str) -> None:
    os.makedirs(p, exist_ok=True)


def safe_filename(name: str) -> str:
    name = os.path.basename(name or "")
    name = name.replace("\x00", "")
    return name or "untitled"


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


def slugify(text: str, max_len: int = 60) -> str:
    text = (text or "").strip()
    if not text:
        return "memo"
    first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "memo")
    first = re.sub(r"^[#>*`\-\s]+", "", first)
    slug = re.sub(r"[^\w\-\u0590-\u05FF]+", "-", first, flags=re.UNICODE)
    slug = re.sub(r"-+", "-", slug).strip("-")
    if not slug:
        slug = "memo"
    if len(slug) > max_len:
        slug = slug[:max_len].rstrip("-")
    return slug


def format_ts(ts: Optional[str]) -> str:
    if not ts:
        return ""
    try:
        return dt.datetime.fromtimestamp(int(ts), tz=dt.timezone.utc).strftime("%Y-%m-%d_%H-%M-%S")
    except Exception:
        return str(ts)


# --------------------------- export from resource.csv ---------------------------

def export_resources(csv_dir: str, assets_root: str) -> Dict[int, Dict[str, str]]:
    """Export resources to disk and return a mapping per memo_id:
    { memo_id: { original_filename: exported_filename, ... }, ... }
    Orphans (no memo_id) go to assets_root/orphans and are not included in the mapping.
    """
    ensure_dir(assets_root)
    mapping: Dict[int, Dict[str, str]] = {}

    res_path = os.path.join(csv_dir, "resource.csv")
    if not os.path.exists(res_path):
        print(f"[error] resource.csv not found in {csv_dir}", file=sys.stderr)
        return mapping

    # Use surrogateescape to preserve arbitrary bytes inside the CSV columns
    with open(res_path, "r", encoding="utf-8", errors="surrogateescape", newline="") as f:
        reader = csv.DictReader(f)
        count = 0
        for row in reader:
            try:
                rid = int(row.get("id") or 0)
            except Exception:
                rid = 0
            filename = row.get("filename") or ""
            memo_id_raw = row.get("memo_id") or ""
            mime = row.get("type") or ""
            # The blob column may contain arbitrary bytes; keep exact bytes by re-encoding
            blob_text = row.get("blob") or ""
            blob_bytes = blob_text.encode("utf-8", errors="surrogateescape")

            # Determine target directory
            if memo_id_raw and str(memo_id_raw).strip():
                try:
                    memo_id = int(float(memo_id_raw))  # handle possible numeric strings
                except Exception:
                    memo_id = 0
            else:
                memo_id = 0

            if memo_id > 0:
                target_dir = os.path.join(assets_root, str(memo_id))
            else:
                target_dir = os.path.join(assets_root, "orphans")

            ensure_dir(target_dir)

            # Fallback filename if missing
            if not filename:
                ext = ""
                if mime == "image/jpeg":
                    ext = ".jpg"
                elif mime == "image/png":
                    ext = ".png"
                elif mime == "image/gif":
                    ext = ".gif"
                filename = f"resource_{rid}{ext}"

            out_path = unique_path(target_dir, filename, rid)
            tmp_path = out_path + ".part"
            try:
                with open(tmp_path, "wb") as out:
                    out.write(blob_bytes)
                os.replace(tmp_path, out_path)
            except Exception as e:
                print(f"[warn] failed to write resource id={rid} -> {out_path}: {e}", file=sys.stderr)
                try:
                    if os.path.exists(tmp_path):
                        os.remove(tmp_path)
                except Exception:
                    pass
                continue

            if memo_id > 0:
                mapping.setdefault(memo_id, {})[filename] = os.path.basename(out_path)

            count += 1
            if count % 200 == 0:
                print(f"Resources exported: {count}")

    return mapping


# --------------------------- export memos from memo.csv ---------------------------

def rewrite_links_with_mapping(content: str, assets_rel_prefix: str, name_map: Dict[str, str]) -> str:
    if not content:
        return content

    def repl(m):
        inner = m.group(1)
        base = safe_filename(os.path.basename(inner))
        mapped = name_map.get(base, base)
        return f"({assets_rel_prefix}{mapped})"

    pattern = re.compile(r"\((?:/file/)([^)]+)\)")
    return pattern.sub(repl, content)


essential_memo_cols = [
    "id",
    "content",
    "created_ts",
    "updated_ts",
    "visibility",
]


def export_memos(csv_dir: str, out_root: str, mapping: Dict[int, Dict[str, str]], rewrite: bool) -> int:
    md_dir = os.path.join(out_root, "markdown")
    ensure_dir(md_dir)

    memo_path = os.path.join(csv_dir, "memo.csv")
    if not os.path.exists(memo_path):
        print(f"[error] memo.csv not found in {csv_dir}", file=sys.stderr)
        return 0

    total = 0
    with open(memo_path, "r", encoding="utf-8", errors="surrogateescape", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                memo_id = int(row.get("id") or 0)
            except Exception:
                memo_id = 0
            content = row.get("content") or ""
            created_ts = row.get("created_ts") or ""
            updated_ts = row.get("updated_ts") or ""
            visibility = row.get("visibility") or ""

            created_part = format_ts(created_ts)
            slug = slugify(content)
            md_name = f"{created_part}-id{memo_id}-{slug}.md" if created_part else f"id{memo_id}-{slug}.md"
            md_path = unique_path(md_dir, md_name, memo_id)

            memo_assets_dir = os.path.join(out_root, "assets", str(memo_id))
            assets_rel_prefix = os.path.relpath(memo_assets_dir, os.path.dirname(md_path)) + "/"
            name_map = mapping.get(memo_id, {})

            final_content = (
                rewrite_links_with_mapping(content, assets_rel_prefix, name_map) if rewrite else content
            )

            fm_lines = ["---"]
            fm_lines.append(f"id: {memo_id}")
            if created_part:
                fm_lines.append(f"created: {created_part}")
            if updated_ts:
                fm_lines.append(f"updated_raw: {updated_ts}")
            if visibility:
                fm_lines.append(f"visibility: {visibility}")
            if name_map:
                fm_lines.append("assets:")
                for original, exported in name_map.items():
                    fm_lines.append(f"  - original: {original}")
                    fm_lines.append(f"    exported: {exported}")
            fm_lines.append("---\n")

            with open(md_path + ".part", "w", encoding="utf-8") as out:
                out.write("\n".join(fm_lines))
                out.write(final_content)
            os.replace(md_path + ".part", md_path)

            total += 1
            if total % 200 == 0:
                print(f"Memos exported: {total}")

    return total


# --------------------------- cli ---------------------------

def main() -> int:
    p = argparse.ArgumentParser(description="Export Memos from CSV to Markdown + assets, preserving links")
    p.add_argument("--csv-dir", required=True, help="Directory containing memo.csv and resource.csv")
    p.add_argument("--out", default="export_csv", help="Output root directory (default: export_csv)")
    p.add_argument("--no-rewrite", action="store_true", help="Do NOT rewrite /file/ links in content")
    args = p.parse_args()

    out_root = args.out
    assets_root = os.path.join(out_root, "assets")
    ensure_dir(out_root)
    ensure_dir(assets_root)

    try:
        mapping = export_resources(args.csv_dir, assets_root)
        total = export_memos(args.csv_dir, out_root, mapping, rewrite=(not args.no_rewrite))
    except Exception as e:
        print(f"[error] {e}", file=sys.stderr)
        return 2

    print(f"Done. Exported {total} memo(s) from CSV.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
