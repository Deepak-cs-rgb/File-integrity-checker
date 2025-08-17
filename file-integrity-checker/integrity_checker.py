
import os
import json
import time
import fnmatch
import argparse
import hashlib
from typing import Dict, List, Optional

def compute_hash(path: str, algo: str) -> str:
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def should_exclude(rel_path: str, patterns: List[str]) -> bool:
    # Support path-style globs like ".git/*" by applying to POSIX-style rel paths
    posix = rel_path.replace("\\", "/")
    for pat in patterns:
        if fnmatch.fnmatch(posix, pat):
            return True
    return False

def walk_files(root: str, exclude: List[str], follow_symlinks: bool=False) -> List[str]:
    files = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=follow_symlinks):
        rel_dir = os.path.relpath(dirpath, root)
        if rel_dir == ".":
            rel_dir = ""
        # Filter directories if fully excluded (pattern ending with "/*")
        # We won't aggressively prune; exclusion is applied to files below.
        for name in filenames:
            full = os.path.join(dirpath, name)
            rel = os.path.join(rel_dir, name) if rel_dir else name
            if should_exclude(rel, exclude):
                continue
            if os.path.islink(full) and not follow_symlinks:
                continue
            if not os.path.isfile(full):
                continue
            files.append((full, rel))
    return files

def build_record(full_path: str, algo: str) -> Dict:
    st = os.stat(full_path)
    rec = {"size": st.st_size, "mtime": st.st_mtime}
    if algo == "both":
        rec["sha256"] = compute_hash(full_path, "sha256")
        rec["md5"] = compute_hash(full_path, "md5")
    else:
        rec[algo] = compute_hash(full_path, algo)
    return rec

def init_baseline(root: str, baseline_path: str, algo: str, exclude: List[str], follow_symlinks: bool):
    files = walk_files(root, exclude, follow_symlinks)
    data = {
        "meta": {
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "root": os.path.abspath(root),
            "algo": algo,
            "exclude": exclude,
            "follow_symlinks": follow_symlinks,
        },
        "files": {}
    }
    for full, rel in files:
        data["files"][rel] = build_record(full, algo)
    with open(baseline_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print(f"[+] Baseline created with {len(data['files'])} files → {baseline_path}")

def verify(root: str, baseline_path: str, algo: Optional[str]=None, exclude: Optional[List[str]]=None, follow_symlinks: Optional[bool]=None) -> Dict:
    with open(baseline_path, "r", encoding="utf-8") as f:
        baseline = json.load(f)

    # Allow overrides; otherwise use baseline meta
    algo = algo or baseline["meta"].get("algo", "sha256")
    exclude = exclude if exclude is not None else baseline["meta"].get("exclude", [])
    follow_symlinks = baseline["meta"].get("follow_symlinks", False) if follow_symlinks is None else follow_symlinks

    current = {}
    files = walk_files(root, exclude, follow_symlinks)
    for full, rel in files:
        current[rel] = build_record(full, algo)

    base_files = set(baseline["files"].keys())
    curr_files = set(current.keys())

    added = sorted(list(curr_files - base_files))
    deleted = sorted(list(base_files - curr_files))
    modified = []

    for rel in sorted(base_files & curr_files):
        b = baseline["files"][rel]
        c = current[rel]
        if algo == "both":
            changed = (b.get("sha256") != c.get("sha256")) or (b.get("md5") != c.get("md5"))
        else:
            changed = (b.get(algo) != c.get(algo))

        if changed or b.get("size") != c.get("size"):
            modified.append(rel)

    result = {
        "summary": {
            "total_baseline": len(base_files),
            "total_current": len(curr_files),
            "added": len(added),
            "deleted": len(deleted),
            "modified": len(modified),
        },
        "added": added,
        "deleted": deleted,
        "modified": modified,
    }

    # Pretty print
    print("=== Verification Report ===")
    print(f"Baseline files: {len(base_files)} | Current files: {len(curr_files)}")
    if added:   print(f"[+] Added ({len(added)}):")
    for a in added: print(f"    + {a}")
    if deleted: print(f"[-] Deleted ({len(deleted)}):")
    for d in deleted: print(f"    - {d}")
    if modified: print(f"[!] Modified ({len(modified)}):")
    for m in modified: print(f"    * {m}")
    if not (added or deleted or modified):
        print("No changes detected ✅")
    return result

def watch(root: str, baseline_path: str, interval: int, algo: Optional[str]=None, exclude: Optional[List[str]]=None, follow_symlinks: Optional[bool]=None):
    print(f"[*] Watching '{root}' every {interval}s. Press Ctrl+C to stop.")
    try:
        while True:
            res = verify(root, baseline_path, algo=algo, exclude=exclude, follow_symlinks=follow_symlinks)
            if any([res["added"], res["deleted"], res["modified"]]):
                print("\a", end="")  # beep in terminal
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\n[!] Stopped watching.")

def parse_args():
    p = argparse.ArgumentParser(description="File Integrity Checker (baseline + verify + watch)")
    sub = p.add_subparsers(dest="cmd", required=True)

    # Common options
    def add_common(sp):
        sp.add_argument("--path", required=True, help="Folder to scan")
        sp.add_argument("--baseline", required=True, help="Baseline JSON path")
        sp.add_argument("--algo", choices=["sha256", "md5", "both"], default=None, help="Hash algorithm (default from baseline or sha256 for init)")
        sp.add_argument("--exclude", action="append", default=None, help="Glob patterns to exclude (can repeat)")
        sp.add_argument("--follow-symlinks", action="store_true", help="Follow symlinks during walk")

    sp_init = sub.add_parser("init", help="Create a new baseline")
    add_common(sp_init)
    sp_init.set_defaults(algo="sha256")  # default for init

    sp_verify = sub.add_parser("verify", help="Verify against baseline")
    add_common(sp_verify)

    sp_watch = sub.add_parser("watch", help="Continuously verify and alert")
    add_common(sp_watch)
    sp_watch.add_argument("--interval", type=int, default=5, help="Seconds between checks")

    return p.parse_args()

def main():
    args = parse_args()

    # Normalize exclude
    exclude = args.exclude if args.exclude is not None else []
    # Ensure patterns use forward slashes for consistency
    exclude = [pat.replace("\\", "/") for pat in exclude]

    if args.cmd == "init":
        init_baseline(args.path, args.baseline, args.algo or "sha256", exclude, args.follow_symlinks)
    elif args.cmd == "verify":
        verify(args.path, args.baseline, algo=args.algo, exclude=exclude, follow_symlinks=args.follow_symlinks)
    elif args.cmd == "watch":
        watch(args.path, args.baseline, args.interval, algo=args.algo, exclude=exclude, follow_symlinks=args.follow_symlinks)

if __name__ == "__main__":
    main()
