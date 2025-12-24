# Quick Reference

## Installation

```bash
# Clone or download this repo
git clone https://github.com/yourusername/memos-exporter.git
cd memos-exporter

# Install uv (once)
curl -LsSf https://astral.sh/uv/install.sh | sh
```

## Commands Cheat Sheet

### Export Everything (Recommended)
```bash
uv run scripts/export_memos.py --db /path/to/memos_prod.db --out export
```
Generates:
- `export/markdown/` — 1000s of .md files
- `export/assets/` — All images/videos

### Export Just Files
```bash
uv run scripts/extract_resources_from_db.py --db memos_prod.db --out assets_only
```

### Export Just Tables (CSV)
```bash
uv run scripts/export_full_db.py --db memos_prod.db --out tables
```

### Create Memo Index (Markdown Table)
```bash
uv run scripts/memo_to_markdown_table.py --db memos_prod.db --out INDEX.md
```

### Validate After Export
```bash
uv run scripts/validation_check.py \
  --db memos_prod.db \
  --markdown-dir export/markdown \
  --assets-dir export/assets
```

## File Structure After Export

```
export/
├── markdown/
│   ├── 2024-04-21_11-37-24-id1-Free-Blue-Team.md
│   ├── 2024-04-21_11-44-10-id4-GitHub.md
│   └── ... (1,492 files)
└── assets/
    ├── 1/
    │   ├── file_0.jpg
    │   └── file_1.jpg
    ├── 2/
    │   └── file_2.png
    └── orphans/
        └── resource_999.pdf
```

## Options

### Don't Rewrite Links
```bash
uv run scripts/export_memos.py --db memos.db --out export --no-rewrite
```

### Custom Output Folder Names
```bash
uv run scripts/export_memos.py --db memos.db --out myexport \
  --markdown-subdir notes \
  --assets-subdir files
```

## Troubleshooting

| Problem | Solution |
|---------|----------|
| "unable to open database file" | Use absolute path: `/Users/me/memos_prod.db` |
| Markdown missing content | Run validation: `validation_check.py` |
| Files are corrupted | Use direct DB, not CSV export |
| Validation shows mismatch | Check if multiple runs created duplicates |

## Output Examples

### Exported Markdown
```markdown
---
id: 1
created: 2024-04-21_11-37-24
visibility: PRIVATE
assets:
  - original: file_1.jpg
    exported: file_1.jpg
---

# Free Blue Team Cyber Security Training

Links:
- https://lnkd.in/eH3UYgp5
- https://lnkd.in/ewiVUkYt
```

### Validation Report
```
============================================================
VALIDATION CHECK
============================================================

📊 Database Statistics:
  db_memos: 1,492
  db_resources: 877
  db_total_size: 0.293 GB

📁 Export Statistics:
  md_count: 1,492
  assets_count: 877
  assets_total_size: 0.293 GB

✅ Validation Results:
  ✓ Markdown count matches (1492 == 1492)
  ✓ Assets count reasonable (877 ≈ 877)
  ✓ File size matches (0.293 GB ≈ 0.293 GB)
```

## Use Cases

### Backup for Migration
```bash
# Export to portable formats
uv run scripts/export_full_db.py --db memos.db --out backup_2024-12-24

# Later, import to Obsidian/Joplin/Notion manually
```

### Obsidian Integration
```bash
# Export
uv run scripts/export_memos.py --db memos.db --out export

# Copy to vault
cp -r export/markdown/* ~/Obsidian/MyVault/
cp -r export/assets/* ~/Obsidian/MyVault/attachments/
```

### Static Website (Hugo/Jekyll)
```bash
# Export
uv run scripts/export_memos.py --db memos.db --out export

# Build site
hugo new site mysite
cp -r export/markdown/* mysite/content/posts/
cp -r export/assets/* mysite/static/images/
hugo server
```

---

**More info:** See [README.md](./README.md) or [docs/](./docs/).
