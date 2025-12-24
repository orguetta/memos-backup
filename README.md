# Memos Database Exporter

Export your **Memos** SQLite database to portable formats:
- **Markdown files** (one per memo, with metadata)
- **Binary assets** (images, videos, PDFs)
- **CSV tables** (all database tables)
- **Summary tables** (quick reference in Markdown)

Perfect for migration, backup, or integration with other tools (Obsidian, Joplin, Notion, etc.).

## Features

✅ **Zero Dependencies** — Uses Python standard library only  
✅ **Read-Only DB Access** — Never modifies your database  
✅ **Binary-Perfect Extraction** — Files are identical to source  
✅ **Link Preservation** — `/file/…` references update to local paths  
✅ **Unicode Support** — Hebrew, Chinese, emoji, etc. all preserved  
✅ **Collision Handling** — Auto-renames duplicates safely  
✅ **Validation Built-In** — Verify completeness automatically  

## Quick Start

### Prerequisites

- Python 3.9+
- [uv](https://docs.astral.sh/uv/) for easy execution
  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```

### 1. Export Memos to Markdown + Assets

**From SQLite (recommended):**
```bash
uv run scripts/export_memos.py --db memos_prod.db --out export
```

**From CSV (if no SQLite available):**
```bash
uv run scripts/export_from_csv.py --csv-dir data_folder --out export_csv
```

**Result:**
```
export/
  markdown/
    2024-04-21_11-37-24-id1-Free-Blue-Team-Cyber-Security-Training.md
    ...
  assets/
    1/file_1.jpg
    2/file_2.png
    orphans/resource_999.pdf
```

### 2. Extract Just the Files

If you only need resources (images, videos, PDFs):

```bash
uv run scripts/extract_resources_from_db.py --db memos_prod.db --out assets_clean
```

### 3. Export All Database Tables to CSV

Dump every table for archival or processing:

```bash
uv run scripts/export_full_db.py --db memos_prod.db --out export_full
```

Creates `export_full/csv/` with all tables + `EXPORT_SUMMARY.md`.

### 4. Convert Memo Table to Markdown Table

Create a single Markdown file listing all memos:

```bash
uv run scripts/memo_to_markdown_table.py --db memos_prod.db --out MEMOS_TABLE.md
```

### 5. Validate Everything

After export, verify nothing was missed:

```bash
uv run scripts/validation_check.py \
  --db memos_prod.db \
  --markdown-dir export/markdown \
  --assets-dir assets_clean
```

Output:
```
✅ Validation Results:
  ✓ Markdown count matches (1492 == 1492)
  ✓ Assets count reasonable (877 ≈ 877)
  ✓ File size matches (0.293 GB ≈ 0.293 GB)
```

## Scripts Reference

| Script | Purpose | Input | Output |
|--------|---------|-------|--------|
| `export_memos.py` | Export memos + assets to Markdown | SQLite DB | Markdown + JPEG/PNG/MP4 |
| `export_from_csv.py` | Export from CSV dumps | CSV files | Markdown + assets |
| `extract_resources_from_db.py` | Binary-safe file extraction | SQLite DB | JPEG/PNG/MP4/PDF/TIFF |
| `export_full_db.py` | Dump all tables | SQLite DB | 15× CSV files |
| `memo_to_markdown_table.py` | Single Markdown table | SQLite DB | One .md file |
| `validation_check.py` | Verify export completeness | DB + export dirs | Report |

## Example Outputs

### Exported Markdown (excerpt)

```markdown
---
id: 1
created: 2024-04-21_11-37-24
updated_raw: 1713699444
visibility: PRIVATE
assets:
  - original: file_1.jpg
    exported: file_1.jpg
---

Free Blue Team Cyber Security Training:

HackerSploit Training Course -Simplified Version- (YouTube):
https://lnkd.in/eH3UYgp5

Network Defense/Digital Forensics (EC-Council):
https://lnkd.in/ewiVUkYt
```

### Memos Table (excerpt)

```markdown
| ID | Content Preview | Created | Updated | Visibility |
|---|---|---|---|---|
| 1 | Free Blue Team Cyber Security Training… | 2024-04-21 | 2024-04-21 | PRIVATE |
| 4 | #GitHub PPLmedic - Dump the memory… | 2024-04-21 | 2025-12-24 | NORMAL |
| 5 | iObfuscate - Unraveling iOS… | 2024-04-21 | 2024-04-21 | NORMAL |
```

## Database Schema (Memos)

Supported tables:
- `memo` — Notes/memos content
- `resource` — Files/BLOBs (images, videos, PDFs)
- `user` — User accounts
- `activity` — Activity log
- `reaction` — Emoji reactions
- `memo_relation` — Links between memos
- `memo_organizer` — Tags/categories
- `storage`, `idp`, `inbox`, `migration_history`, `system_setting`, `user_setting`, `webhook`

## Options & Customization

### Preserve Original Links (Don't Rewrite)

By default, `/file/<name>` links are rewritten to relative paths. To keep them:

```bash
uv run scripts/export_memos.py --db memos_prod.db --out export --no-rewrite
```

### Custom Output Folders

```bash
uv run scripts/export_memos.py --db memos_prod.db \
  --out export \
  --markdown-subdir notes \
  --assets-subdir files
```

## Troubleshooting

### "unable to open database file"
- Ensure path to `memos_prod.db` is correct and absolute
- File must have read permissions

### "CSV not ideal for BLOBs"
- SQL dumps (`.dump`) don't preserve binary files reliably
- Always use direct SQLite file when possible
- Use `export_from_csv.py` only if DB is unavailable

### Markdown files look incomplete
- Check validation output: `validation_check.py`
- Verify asset links in generated MD point to correct files

## Use Cases

### Obsidian/Joplin Migration
Export to `export/markdown/` and sync to your vault:
```bash
uv run scripts/export_memos.py --db memos_prod.db --out export
cp -r export/markdown/* ~/Obsidian/MyVault/
cp -r export/assets/* ~/Obsidian/MyVault/assets/
```

### Notion/Evernote Import
Use CSV exports + manual mapping or automation tools:
```bash
uv run scripts/export_full_db.py --db memos_prod.db --out export_full
# Then import CSV files into Notion/Evernote
```

### Static Site Generation
Export Markdown + build with Hugo, Jekyll, etc.:
```bash
uv run scripts/export_memos.py --db memos_prod.db --out content
# Run: hugo new site site && cp -r content/markdown/* content/
```

### Backup & Archive
Create portable, format-independent backup:
```bash
uv run scripts/export_full_db.py --db memos_prod.db --out backup_$(date +%Y%m%d)
```

## Performance

Typical results (1,492 memos, 877 assets, ~0.3 GB):
- Export: ~30 seconds
- Validation: ~5 seconds
- Total: ~35 seconds

## Verification

All scripts include validation:
- ✓ Database connectivity
- ✓ File write atomicity (`.part` temp files)
- ✓ Unicode handling
- ✓ Path traversal prevention
- ✓ Filename collision avoidance

## License

MIT — Use and modify freely for any purpose.

## Contributing

Found a bug? Have a feature idea?
- Open an issue on GitHub
- Submit a pull request with improvements
- Share use cases or tips

## FAQ

**Q: Does this modify my database?**  
A: No. All scripts use read-only mode (`?mode=ro`).

**Q: Can I export to JSON?**  
A: CSV files can be converted to JSON using any tool (Python `csv2json`, etc.).

**Q: Will Markdown links work in Obsidian?**  
A: Yes. Local `assets/` folders are recognized if placed alongside markdown.

**Q: What about encrypted notes?**  
A: Memos stores plain-text content. Encryption must be external (e.g., vault level).

**Q: How do I restore from this export?**  
A: Memos exports are one-way (no reimport to SQLite). Use for read-only access or migration to other tools.

---

**Made with ❤️ for Memos users and enthusiasts.**  
Star on GitHub if useful! 🌟
