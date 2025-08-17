# 🔐 File Integrity Checker (Python)

A small, production-ready tool to **hash files (SHA-256/MD5)**, store a **baseline**, and **alert on changes** (modified, new, deleted). No external dependencies.

## ✨ Features
- Initialize a baseline for a folder (recursive)
- Verify current files against the baseline
- Watch mode (polling) to continuously alert on changes
- Choose hash algorithm: SHA-256 (default), MD5, or both
- Exclude patterns (e.g., `--exclude "*.tmp" --exclude ".git/*"`)
- Clean, readable CLI output + machine-readable JSON baseline

## 🧩 How it works
1. `init` walks the directory and hashes files → saves to a JSON baseline.
2. `verify` recomputes hashes and compares with baseline → reports changes.
3. `watch` repeats `verify` every N seconds and prints alerts.

## 🚀 Quickstart
```bash
# 1) Create a baseline for a folder (e.g., your project folder)
python integrity_checker.py init --path "C:/Users/you/Documents/myfolder" --baseline baseline.json

# 2) Verify later
python integrity_checker.py verify --path "C:/Users/you/Documents/myfolder" --baseline baseline.json

# 3) Watch for changes every 5 seconds
python integrity_checker.py watch --path "C:/Users/you/Documents/myfolder" --baseline baseline.json --interval 5
```

## 🔧 Options
- `--algo` : `sha256` (default), `md5`, or `both`
- `--exclude` : glob patterns to skip (can be repeated)
- `--follow-symlinks` : follow symlinks (off by default)
- `--interval` : seconds between checks in watch mode

## 🛡️ Notes / Best Practices
- Store baselines securely (read-only) to reduce tampering risk.
- Prefer **SHA-256** for integrity (MD5 is faster but weaker).
- Keep sensitive folders out of the baseline with `--exclude`.
- For very large trees, increase `--interval` to reduce CPU usage.

## 📄 Baseline JSON format
```json
{
  "meta": {
    "created_at": "2025-08-17T00:00:00Z",
    "root": "C:/path",
    "algo": "sha256"
  },
  "files": {
    "relative/path/to/file.txt": {
      "size": 123,
      "mtime": 1710000000.0,
      "sha256": "abcdef..."
    }
  }
}
```

## 🧪 Example
```bash
python integrity_checker.py init --path . --baseline baseline.json --exclude ".git/*" --exclude "__pycache__/*"
python integrity_checker.py verify --path . --baseline baseline.json
python integrity_checker.py watch --path . --baseline baseline.json --interval 3
```

## 🧾 Resume line
**Built a Python File Integrity Checker** that creates a cryptographic hash baseline (SHA-256/MD5), detects file tampering (modified/new/deleted), and provides a watch mode for real-time alerts with exclude rules and JSON reporting.
```