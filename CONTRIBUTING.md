# Contributing

Thank you for your interest in contributing to Memos Exporter! 

## How to Contribute

### Reporting Issues
- **Found a bug?** Open an [Issue](https://github.com/yourusername/memos-exporter/issues)
- Include:
  - Python version (`python --version`)
  - Database size/version
  - Full error message
  - Steps to reproduce

### Submitting Changes

1. **Fork** the repository
2. **Create a branch**: `git checkout -b feature/your-feature`
3. **Make changes** following the guidelines below
4. **Test** locally: `uv run scripts/*.py --help`
5. **Commit** with clear messages: `git commit -m "Add: feature description"`
6. **Push** and **open a Pull Request**

## Code Style

- Follow [PEP 8](https://pep8.org/)
- Use type hints where helpful
- Add docstrings to functions
- Keep functions focused and testable

## Adding Features

See [docs/DEVELOPMENT.md](./docs/DEVELOPMENT.md) for:
- Project architecture
- How to add new exporters
- Testing guidelines

## Example: New Feature

Want to add JSON export? Create `scripts/export_to_json.py`:

```python
#!/usr/bin/env python3
"""Export memos to JSON format."""
import json
import sqlite3

def export_json(db_path: str, out_path: str) -> int:
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("SELECT * FROM memo")
    memos = [dict(row) for row in cur.fetchall()]
    
    with open(out_path, "w") as f:
        json.dump(memos, f, indent=2)
    
    return len(memos)

if __name__ == "__main__":
    # Add argparse and main() wrapper...
```

Then update `README.md` with usage.

## License

By contributing, you agree your code will be licensed under MIT.

---

Questions? Open an issue or ask in discussions!
