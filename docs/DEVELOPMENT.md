# Development Guide

## Project Structure

```
memos-export/
├── README.md                      # Main documentation
├── DEVELOPMENT.md                 # This file
├── pyproject.toml                 # Python project config (uv)
├── .gitignore                     # Git ignore rules
│
├── scripts/                       # Exporters and utilities
│   ├── export_memos.py            # Main exporter (SQLite → Markdown)
│   ├── export_from_csv.py         # Alternative (CSV → Markdown)
│   ├── extract_resources_from_db.py # Binary file extraction
│   ├── export_full_db.py          # Table dumper (CSV)
│   ├── memo_to_markdown_table.py  # Markdown table generator
│   └── validation_check.py        # Validation & verification
│
├── docs/                          # Documentation
│   ├── SCHEMA.md                  # Database schema explanation
│   ├── FORMATS.md                 # Output formats
│   └── EXAMPLES.md                # Real-world examples
│
└── examples/                      # Example outputs
    ├── sample_export/
    │   ├── markdown/              # Sample .md files
    │   └── assets/                # Sample images
    └── sample_memos_table.md      # Sample table output
```

## Architecture

### Core Design Principles

1. **Read-Only Access** — Never modify source database
   ```python
   uri = f"file:{path}?mode=ro"
   conn = sqlite3.connect(uri, uri=True)
   ```

2. **Atomic Writes** — Prevent corruption on interruption
   ```python
   with open(path + ".part", "wb") as f:
       f.write(data)
   os.replace(tmp_path, path)  # atomic
   ```

3. **Safe Filenames** — Prevent directory traversal
   ```python
   safe = os.path.basename(filename)  # strip ../ or /
   ```

4. **Collision Handling** — Auto-rename duplicates
   ```python
   if os.path.exists(path):
       path = f"{root}-{id}-{n}{ext}"
   ```

5. **Unicode Preservation** — Handle all scripts
   ```python
   with open(path, encoding="utf-8", errors="surrogateescape") as f:
   ```

### Data Flow

#### Export Memos (SQLite → Markdown)
```
memos_prod.db
    ↓
SELECT * FROM memo
    ↓
For each row:
  - Create unique filename (YYYY-MM-DD-id-slug.md)
  - Write YAML front matter (id, created, updated, visibility, assets)
  - Rewrite /file/ links to relative paths
  - Write content (UTF-8)
    ↓
export/markdown/*.md
export/assets/<memo_id>/*.jpg
```

#### Extract Resources (SQLite → Files)
```
memos_prod.db
    ↓
SELECT id, filename, blob, memo_id FROM resource WHERE blob IS NOT NULL
    ↓
For each row:
  - Determine directory (by_memo/<memo_id>/ or orphans/)
  - Write blob to disk atomically
  - Track filename mappings
    ↓
assets_clean/by_memo/<id>/*.jpg
assets_clean/orphans/*.jpg
```

#### Export All Tables (SQLite → CSV)
```
memos_prod.db
    ↓
For each table:
  - SELECT * FROM <table>
  - Write to CSV
  - Generate summary stats
    ↓
export_full/csv/*.csv
export_full/EXPORT_SUMMARY.md
```

## Key Functions

### Common Utilities

```python
# Read-only connection
conn = connect_readonly(db_path)

# Safe filename from user input
safe = safe_filename(name)  # removes ../, NUL, etc.

# Unique path (handles collisions)
path = unique_path(base_dir, preferred, row_id)

# Timestamp formatting (timezone-aware)
ts_str = format_ts(unix_ts)  # "2024-04-21_11-37-24"

# MIME type → extension
ext = guess_ext("image/jpeg")  # ".jpg"
```

### Script Entrypoints

Each script follows the pattern:
```python
def main() -> int:
    p = argparse.ArgumentParser(...)
    p.add_argument("--db", required=True, ...)
    p.add_argument("--out", default="export", ...)
    args = p.parse_args()
    
    try:
        export_all(args.db, args.out, ...)
        print(f"✓ Done. Exported X items.")
        return 0
    except Exception as e:
        print(f"[error] {e}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
```

## Adding New Features

### Example: Add JSON Export

1. Create `scripts/export_to_json.py`:
   ```python
   import json
   import sqlite3
   from typing import Any
   
   def export_to_json(db_path: str, out_path: str) -> int:
       conn = connect_readonly(db_path)
       cur = conn.cursor()
       
       cur.execute("SELECT * FROM memo ORDER BY id")
       memos = [dict(row) for row in cur.fetchall()]
       
       with open(out_path, "w") as f:
           json.dump(memos, f, indent=2)
       
       return len(memos)
   ```

2. Update `README.md` with usage:
   ```bash
   uv run scripts/export_to_json.py --db memos_prod.db --out memos.json
   ```

3. Test locally:
   ```bash
   uv run scripts/export_to_json.py --db /path/to/test.db --out test.json
   ```

### Example: Add Obsidian Frontmatter

Modify `export_memos.py` to add Obsidian-specific fields:

```python
fm_lines = ["---"]
fm_lines.append(f"id: {memo_id}")
fm_lines.append(f"created: {created_part}")
fm_lines.append(f"tags: [memos, archived]")  # Obsidian tag
fm_lines.append(f"aliases: [{slug}]")  # Obsidian alias
fm_lines.append("---\n")
```

## Testing

### Manual Test

1. Create a small test database:
   ```bash
   sqlite3 test.db ".read schema.sql"
   sqlite3 test.db "INSERT INTO memo VALUES (1, 'uid', 1, 1000, 1000, 'NORMAL', 'Test memo', 'PRIVATE', '{}', 0);"
   ```

2. Run export:
   ```bash
   uv run scripts/export_memos.py --db test.db --out test_export
   ```

3. Verify output:
   ```bash
   ls -la test_export/markdown/
   cat test_export/markdown/*.md
   ```

### Validation Script

Always run validation after export:
```bash
uv run scripts/validation_check.py \
  --db test.db \
  --markdown-dir test_export/markdown \
  --assets-dir test_export/assets
```

## Common Issues & Solutions

### Issue: "sqlite3.OperationalError: unable to open database file"
**Cause:** Path to DB is relative or incorrect  
**Solution:** Use absolute path
```bash
uv run scripts/export_memos.py --db /Users/me/memos_prod.db --out export
```

### Issue: Markdown files have ? or corrupted characters
**Cause:** Encoding issue with non-ASCII filenames  
**Solution:** Ensure UTF-8 is used (already done in code)
```python
with open(path, "w", encoding="utf-8") as f:
```

### Issue: Assets folder is empty or incomplete
**Cause:** BLOB column is NULL or corrupted in CSV  
**Solution:** Use SQLite directly, not CSV
```bash
uv run scripts/extract_resources_from_db.py --db memos_prod.db --out assets
```

## Performance Tips

1. **Use SSD** — Fast I/O for writing 1000s of files
2. **Avoid network mounts** — Export locally, then upload
3. **Profile large databases** — Add progress output every N items
   ```python
   if count % 500 == 0:
       print(f"Progress: {count}/{total}…")
   ```

## Maintenance

### Update Python Version
- Scripts target Python 3.9+ (using `from __future__ import annotations`)
- Test with `uv` (which handles versions automatically)

### Add Dependencies (if needed)
Update `pyproject.toml`:
```toml
[project]
dependencies = [
    "some-package>=1.0",
]
```

Then run:
```bash
uv sync
```

## Git Workflow

1. **Before commit:**
   ```bash
   git status
   git diff scripts/
   ```

2. **Create .gitignore:**
   ```
   *.pyc
   __pycache__/
   .venv/
   export/
   test_*.db
   ```

3. **Commit scripts only:**
   ```bash
   git add scripts/ README.md pyproject.toml
   git commit -m "Add: new export feature for JSON"
   ```

4. **Don't commit:**
   - `.db` files
   - `export/` or `export_*` folders
   - Temporary test files

## Resources

- [SQLite Python docs](https://docs.python.org/3/library/sqlite3.html)
- [Python argparse](https://docs.python.org/3/library/argparse.html)
- [Memos GitHub](https://github.com/usememos/memos)
- [uv package manager](https://docs.astral.sh/uv/)

---

**Questions?** Open an issue on GitHub!
