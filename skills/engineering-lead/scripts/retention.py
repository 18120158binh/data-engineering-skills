#!/usr/bin/env python3
"""Plan and apply retention for a repository's task folder (.pm/).

  retention.py plan    [--pm .pm] [--json]           list candidates by class; changes nothing
  retention.py apply   [--pm .pm]                    carry out the plan (only on this explicit command)
  retention.py summary [--pm .pm] --task <task-id>   write a draft .pm/archive/<task-id>.md to fill in

Classes:
  temp       removable now: watch markers, *.pid, port-forward logs, empty task folders,
             duplicate files (checked by SHA-256 when planned and again before removal)
  archive    a closed task past keep_days: its summary goes to .pm/archive/<task>.md and the
             index, then the folder is removed (git checkouts inside it through git); files
             marked keep stay where they are
  snapshot   an old top-level state snapshot: moved to .pm/archive/snapshots/
  keep       protected, with the reason: an active or unclear task, an open incident or RCA,
             a path a running process uses, a keep mark, the lesson log, the top-level state,
             a checkout with uncommitted or unpushed work, anything the script cannot decide

Settings come from .pm/retention.yaml (flat keys, lists as "- item"); see references/retention.md.
Exit code 0 when the plan or apply ran; 1 when apply refused or an action failed; 2 on a usage error.
"""

import argparse
import datetime as dt
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

DEFAULTS = {
    "keep_days": 14,
    "size_cap_mb": 1024,
    "lesson_log": "retros.md",
    "temp": ["*.watched", "*.pid", "*port-forward*.log", "*.tmp"],
    "snapshots": ["state-*.md"],
    "keep": [],
    "duplicate_min_kb": 1024,
}
ALWAYS_KEEP = ("state.md", "retention.yaml", "archive", ".watch-stamps.json")
KEEP_MARKS = (".keep", "KEEP")
SUMMARY_HEADINGS = (
    "Goal",
    "Outcome",
    "Decisions",
    "Changes",
    "Lessons",
    "Unresolved",
    "Evidence",
)


def load_config(pm):
    cfg = {k: (list(v) if isinstance(v, list) else v) for k, v in DEFAULTS.items()}
    path = os.path.join(pm, "retention.yaml")
    if not os.path.exists(path):
        return cfg
    key = None
    with open(path, encoding="utf-8") as f:
        for n, raw in enumerate(f, 1):
            line = raw.split(" #")[0].rstrip()
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            item = re.match(r"\s+-\s+(.+)$", line)
            if item and key and isinstance(cfg.get(key), list):
                cfg[key].append(item.group(1).strip().strip("\"'"))
                continue
            kv = re.match(r"([a-z_]+):\s*(.*)$", line)
            if not kv or kv.group(1) not in DEFAULTS:
                raise ValueError(f"{path}:{n}: cannot read {line.strip()!r}")
            key, value = kv.group(1), kv.group(2).strip()
            if isinstance(DEFAULTS[key], list):
                cfg[key] = []  # a listed key replaces the default list
            elif isinstance(DEFAULTS[key], int):
                cfg[key] = int(value)
            else:
                cfg[key] = value.strip("\"'")
    return cfg


def local_date(ts=None):
    """A date in the machine's local time zone."""
    now = dt.datetime.now().astimezone()
    return (dt.datetime.fromtimestamp(ts, tz=now.tzinfo) if ts else now).date()


def size_of(path):
    if os.path.islink(path) or os.path.isfile(path):
        return os.lstat(path).st_size
    total = 0
    for root, dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.lstat(os.path.join(root, name)).st_size
            except OSError:
                pass
    return total


def human(n):
    for unit in ("B", "K", "M", "G"):
        if n < 1024 or unit == "G":
            return f"{n:.0f}{unit}" if unit == "B" else f"{n:.1f}{unit}"
        n /= 1024


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def process_refs():
    """Command lines and working folders of running processes, or None when they cannot be read."""
    refs = []
    if os.path.isdir("/proc"):
        for pid in os.listdir("/proc"):
            if not pid.isdigit() or int(pid) == os.getpid():
                continue
            try:
                with open(f"/proc/{pid}/cmdline", "rb") as f:
                    refs.extend(
                        a.decode("utf-8", "replace") for a in f.read().split(b"\0") if a
                    )
                refs.append(os.readlink(f"/proc/{pid}/cwd"))
            except OSError:
                continue
        return refs
    try:
        out = subprocess.run(
            ["ps", "-eo", "args="], capture_output=True, text=True, check=True
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return out.split()


def referenced(path, refs):
    """True when a process argument or working folder is the path, inside it, or mentions it."""
    pats = [
        re.compile(re.escape(p) + r"(?:/|$|[\s\"'])")
        for p in {path, os.path.realpath(path)}
    ]
    return any(pat.search(ref) for ref in refs for pat in pats)


def read_state(task_dir):
    """(status, closed date or None, text) of a task's state.md; status None when there is none."""
    path = os.path.join(task_dir, "state.md")
    if not os.path.isfile(path):
        return None, None, ""
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    m = re.search(
        r"\bstatus:[ \t]*([A-Za-z][A-Za-z -]*?)[ \t]*(?:\||$)", text, re.MULTILINE
    )
    status = m.group(1).lower() if m else "unreadable"
    closed_line = re.search(r"^CLOSED\b(.*)$", text, re.MULTILINE)
    if closed_line:
        if status != "unreadable" and not status.startswith("closed"):
            status = "contradictory"
        else:
            status = "closed"
    date = None
    d = re.search(r"(\d{4}-\d{2}-\d{2})", closed_line.group(1)) if closed_line else None
    if d:
        date = dt.date.fromisoformat(d.group(1))
    elif status == "closed":
        date = local_date(os.path.getmtime(path))
    return status, date, text


def open_incident(text):
    return re.search(
        r"^\s*[-*]?\s*(incident|rca):\s*(open|unresolved)",
        text,
        re.IGNORECASE | re.MULTILINE,
    )


def git(path, *args):
    return subprocess.run(
        ["git", "-C", path, *args], capture_output=True, text=True, check=False
    )


def checkouts(root):
    found = []
    for dirpath, dirs, files in os.walk(root):
        if ".git" in dirs or ".git" in files:
            found.append(dirpath)
            dirs[:] = []
    return found


def checkout_problem(path):
    """Why a git checkout cannot be removed, or None when it holds nothing that is not upstream."""
    status = git(path, "status", "--porcelain")
    if status.returncode:
        return "git cannot read it"
    changes = [line for line in status.stdout.splitlines() if line]
    if changes:
        return f"{len(changes)} uncommitted change(s)"
    if git(path, "rev-parse", "--verify", "-q", "HEAD").returncode:
        return None  # nothing committed
    on_remote = git(path, "branch", "-r", "--contains", "HEAD")
    if on_remote.returncode or not on_remote.stdout.strip():
        return "HEAD is on no remote branch (unpushed work?)"
    unpushed = git(path, "log", "--branches", "--not", "--remotes", "--oneline")
    if unpushed.stdout.strip():
        return "a local branch has commits on no remote"
    return None


def keep_marked(path, pm, cfg):
    rel = os.path.relpath(path, pm)
    if any(fnmatch.fnmatch(rel, pat) for pat in cfg["keep"]):
        return True
    return os.path.isdir(path) and any(
        os.path.exists(os.path.join(path, m)) for m in KEEP_MARKS
    )


def kept_inside(task_dir, pm, cfg):
    kept = []
    for dirpath, dirs, files in os.walk(task_dir):
        for name in list(dirs) + files:
            p = os.path.join(dirpath, name)
            if keep_marked(p, pm, cfg):
                kept.append(p)
                if name in dirs:
                    dirs.remove(name)
    return kept


def summary_problem(pm, task):
    path = os.path.join(pm, "archive", f"{task}.md")
    if not os.path.isfile(path):
        return f"no summary: run `retention.py summary --task {task}` and fill it in"
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if "TODO" in text:
        return f"{path} still has TODO"
    missing = [
        h for h in SUMMARY_HEADINGS if not re.search(rf"^## {h}\b", text, re.MULTILINE)
    ]
    if missing:
        return f"{path} lacks: {', '.join(missing)}"
    return None


def plan(pm, cfg, refs, today=None):
    today = today or local_date()
    items = []

    def add(cls, path, reason, **extra):
        items.append(
            {
                "class": cls,
                "path": path,
                "size": size_of(path),
                "reason": reason,
                **extra,
            }
        )

    protected = set(ALWAYS_KEEP) | {cfg["lesson_log"]}
    tasks = []
    for name in sorted(os.listdir(pm)):
        path = os.path.join(pm, name)
        if os.path.islink(path):
            add("keep", path, "a symlink: not followed")
        elif name in protected:
            add(
                "keep", path, "protected (lesson log, top-level state, config, archive)"
            )
        elif keep_marked(path, pm, cfg):
            add("keep", path, "marked keep")
        elif refs is not None and referenced(path, refs):
            add("keep", path, "a running process uses it")
        elif os.path.isfile(path):
            if any(fnmatch.fnmatch(name, p) for p in cfg["temp"]):
                add("temp", path, "temporary file")
            elif any(fnmatch.fnmatch(name, p) for p in cfg["snapshots"]):
                age = (today - local_date(os.path.getmtime(path))).days
                if age >= cfg["keep_days"]:
                    add("snapshot", path, f"state snapshot, {age} days old")
                else:
                    add("keep", path, f"state snapshot, {age} days old")
            else:
                add("keep", path, "not a known kind: unsure")
        else:
            tasks.append((name, path))

    for name, path in tasks:
        if not os.listdir(path):
            add("temp", path, "empty task folder")
            continue
        status, closed, text = read_state(path)
        if status is None:
            add("keep", path, "no state.md: unsure; close it with a CLOSED line first")
            continue
        if status != "closed":
            add("keep", path, f"task status: {status}")
            continue
        if open_incident(text):
            add("keep", path, "an incident or RCA is still open")
            continue
        if refs is None:
            add("keep", path, "cannot read running processes: unsure")
            continue
        busy = [
            os.path.join(r, n)
            for r, ds, fs in os.walk(path)
            for n in ds + fs
            if referenced(os.path.join(r, n), refs)
        ]
        if busy:
            add("keep", path, f"a running process uses {busy[0]}")
            continue
        for dirpath, dirs, files in os.walk(path):
            if ".git" in dirs or ".git" in files:
                dirs[:] = []  # a checkout's files belong to its repository
                continue
            for f in files:
                if any(fnmatch.fnmatch(f, p) for p in cfg["temp"]):
                    add(
                        "temp",
                        os.path.join(dirpath, f),
                        "temporary file in a closed task",
                    )
        age = (today - closed).days
        if age < cfg["keep_days"]:
            add(
                "keep",
                path,
                f"closed {age} days ago (keep_days {cfg['keep_days']})",
                dedupe=True,
                kept=kept_inside(path, pm, cfg),
            )
            continue
        stuck = [(c, checkout_problem(c)) for c in checkouts(path)]
        stuck = [(c, why) for c, why in stuck if why]
        if stuck:
            add("keep", path, f"checkout {stuck[0][0]}: {stuck[0][1]}")
            continue
        kept = kept_inside(path, pm, cfg)
        reason = f"closed {age} days ago"
        problem = summary_problem(pm, name)
        add(
            "archive",
            path,
            reason + (f"; blocked: {problem}" if problem else ""),
            task=name,
            ready=problem is None,
            dedupe=problem is not None,
            kept=kept,
        )

    add_duplicates(items, pm, cfg)
    return items


def add_duplicates(items, pm, cfg):
    """Large copies inside closed tasks that stay for now, of a file found elsewhere in the task folder.

    Any copy may be the original, a protected one included; only a copy inside such a task and
    not marked keep is removed, and at least one copy always stays.
    """
    dedupable = [i for i in items if i.get("dedupe")]
    archived = [i["path"] for i in items if i["class"] == "archive" and i["ready"]]
    skip = archived + [i["path"] for i in items if i["class"] in ("temp", "snapshot")]
    kept = [k for i in dedupable for k in i.get("kept", [])]

    def under(p, roots):
        return any(p == r or p.startswith(r + os.sep) for r in roots)

    by_size = {}
    for root, dirs, files in os.walk(pm):
        dirs[:] = [d for d in dirs if d != ".git"]
        for f in files:
            p = os.path.join(root, f)
            if os.path.islink(p) or under(p, skip):
                continue
            s = os.path.getsize(p)
            if s >= cfg["duplicate_min_kb"] * 1024:
                by_size.setdefault(s, []).append(p)
    removable = [i["path"] for i in dedupable]
    never = set(ALWAYS_KEEP) | {cfg["lesson_log"]}
    for paths in by_size.values():
        if len(paths) < 2:
            continue
        by_hash = {}
        for p in sorted(paths):
            by_hash.setdefault(sha256(p), []).append(p)
        for digest, same in by_hash.items():
            copies = [
                p
                for p in same
                if under(p, removable)
                and not under(p, kept)
                and os.path.basename(p) not in never
            ]
            stays = [p for p in same if p not in copies] or copies[:1]
            for dup in copies:
                if dup in stays:
                    continue
                items.append(
                    {
                        "class": "temp",
                        "path": dup,
                        "size": os.path.getsize(dup),
                        "reason": f"duplicate of {stays[0]}",
                        "original": stays[0],
                        "sha256": digest,
                    }
                )


def show(text):
    """Paths in a line, relative to the current folder."""
    return text.replace(os.getcwd() + os.sep, "")


def report(items, cfg, pm):
    order = ("temp", "snapshot", "archive", "keep")
    for cls in order:
        rows = [i for i in items if i["class"] == cls]
        if not rows:
            continue
        print(f"{cls} ({len(rows)}, {human(sum(i['size'] for i in rows))})")
        groups = {}
        for i in rows:
            groups.setdefault((os.path.dirname(i["path"]), i["reason"]), []).append(i)
        for (folder, reason), same in groups.items():
            if len(same) > 5:
                names = sorted(os.path.basename(i["path"]) for i in same)
                print(
                    f"  {human(sum(i['size'] for i in same)):>7}  {show(folder)}/"
                    f"{{{names[0]} .. {names[-1]}}} ({len(same)} files)  {reason}"
                )
                rows = [i for i in rows if i not in same]
        for i in rows:
            print(f"  {human(i['size']):>7}  {show(i['path'])}  {show(i['reason'])}")
            for k in i.get("kept", []):
                print(f"           keeps {show(k)}")
    total = size_of(pm)
    freed = sum(
        i["size"]
        for i in items
        if i["class"] == "temp" or (i["class"] == "archive" and i["ready"])
    )
    print(f"total {human(total)}; apply would free about {human(freed)}")
    if total > cfg["size_cap_mb"] * 1024 * 1024:
        print(f"over size_cap_mb {cfg['size_cap_mb']}: look at the keep rows above")


def remove(path):
    if os.path.isdir(path) and not os.path.islink(path):
        shutil.rmtree(path)
    else:
        os.remove(path)


def remove_checkout(path):
    if os.path.isfile(os.path.join(path, ".git")):
        common = git(path, "rev-parse", "--path-format=absolute", "--git-common-dir")
        if common.returncode:
            raise RuntimeError(f"cannot find the repository of worktree {path}")
        out = subprocess.run(
            ["git", "--git-dir", common.stdout.strip(), "worktree", "remove", path],
            capture_output=True,
            text=True,
            check=False,
        )
        if out.returncode:
            raise RuntimeError(f"git worktree remove {path}: {out.stderr.strip()}")
        subprocess.run(
            ["git", "--git-dir", common.stdout.strip(), "worktree", "prune"],
            check=False,
        )
    else:
        shutil.rmtree(path)


def archive_task(item, pm, today):
    path, task = item["path"], item["task"]
    kept = item["kept"]
    for c in checkouts(path):
        if any(k == c or k.startswith(c + os.sep) for k in kept):
            continue
        why = checkout_problem(c)
        if why:
            raise RuntimeError(f"{c}: {why}")
        remove_checkout(c)
    for root, dirs, files in os.walk(path, topdown=False):
        for name in files + dirs:
            p = os.path.join(root, name)
            if any(
                p == k or k.startswith(p + os.sep) or p.startswith(k + os.sep)
                for k in kept
            ):
                continue
            if os.path.lexists(p):
                remove(p)
    if not kept and os.path.isdir(path):
        os.rmdir(path)
    summary = os.path.join(pm, "archive", f"{task}.md")
    with open(summary, "a", encoding="utf-8") as f:
        f.write(
            f"\n## Removed\n\n{today}: {os.path.relpath(path, pm)} ({human(item['size'])})"
            " removed by retention.py."
        )
        if kept:
            f.write(
                " Kept in place: "
                + ", ".join(os.path.relpath(k, pm) for k in kept)
                + "."
            )
        f.write("\n")
    index = os.path.join(pm, "archive", "index.md")
    new = not os.path.exists(index)
    with open(index, "a", encoding="utf-8") as f:
        if new:
            f.write("# Archived tasks\n\n")
        f.write(f"- {today} {task}: [summary]({task}.md)")
        if kept:
            f.write(
                " (evidence kept: "
                + ", ".join(os.path.relpath(k, pm) for k in kept)
                + ")"
            )
        f.write("\n")


def apply(pm, cfg, refs):
    if refs is None:
        print("refused: cannot read running processes, so nothing is safe to remove")
        return 1
    today = local_date()
    failed = 0
    for item in plan(pm, cfg, refs, today):
        path = item["path"]
        try:
            if item["class"] == "temp" and "original" in item:
                if (
                    not os.path.exists(item["original"])
                    or sha256(item["original"]) != item["sha256"]
                    or sha256(path) != item["sha256"]
                ):
                    print(f"skipped {path}: checksums no longer match")
                    continue
                os.remove(path)
            elif item["class"] == "temp":
                remove(path)
            elif item["class"] == "snapshot":
                dest = os.path.join(pm, "archive", "snapshots")
                os.makedirs(dest, exist_ok=True)
                if os.path.exists(os.path.join(dest, os.path.basename(path))):
                    print(f"skipped {path}: already in {dest}")
                    continue
                shutil.move(path, dest)
            elif item["class"] == "archive":
                if not item["ready"]:
                    print(f"skipped {show(path)}: {show(item['reason'])}")
                    continue
                archive_task(item, pm, today)
            else:
                continue
            print(f"{item['class']}: {show(path)} ({human(item['size'])})")
        except (OSError, RuntimeError) as err:
            failed += 1
            print(f"failed {show(path)}: {err}")
    return 1 if failed else 0


def section(text, *names):
    for name in names:
        m = re.search(
            rf"^## {name}\s*\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL
        )
        if m and m.group(1).strip():
            return m.group(1).strip()
    return "TODO"


def write_summary(pm, task, cfg):
    path = os.path.join(pm, task)
    status, closed, text = read_state(path)
    if status != "closed":
        print(f"refused: {task} is not closed (status: {status})")
        return 1
    dest = os.path.join(pm, "archive", f"{task}.md")
    if os.path.exists(dest):
        print(f"refused: {dest} exists")
        return 1
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    title = text.splitlines()[0].lstrip("# ").strip() if text else task
    body = f"""# {title}

Closed {closed}. Draft from {task}/state.md: replace every TODO, then run retention.py apply.

## Goal

{section(text, "Task")}

## Outcome

{section(text, "Delivery", "Outcome")}

## Decisions

Each with who decided and when.

{section(text, "Decisions")}

## Changes

PR/MR references with their merge SHAs.

{section(text, "Commits and review")}

## Lessons

{section(text, "Retrospective")}
See the lesson log: {cfg["lesson_log"]}.

## Unresolved

{section(text, "Blocker and next action", "Unresolved")}

## Evidence

Where the full evidence went: a path kept in place (marked keep), an artifact, or a PR note. TODO
"""
    with open(dest, "w", encoding="utf-8") as f:
        f.write(body)
    print(dest)
    return 0


def main():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("plan")
    pl.add_argument("--json", action="store_true")
    ap = sub.add_parser("apply")
    sm = sub.add_parser("summary")
    sm.add_argument("--task", required=True)
    for s in (pl, ap, sm):
        s.add_argument("--pm", default=".pm")
    args = p.parse_args()
    pm = os.path.abspath(args.pm)
    if not os.path.isdir(pm):
        p.error(f"{args.pm} is not a folder")
    try:
        cfg = load_config(pm)
    except ValueError as err:
        p.error(str(err))
    if args.cmd == "summary":
        if os.sep in args.task or args.task.startswith("."):
            p.error("--task is a folder name under the task folder")
        sys.exit(write_summary(pm, args.task, cfg))
    refs = process_refs()
    if args.cmd == "apply":
        sys.exit(apply(pm, cfg, refs))
    items = plan(pm, cfg, refs)
    if args.json:
        print(json.dumps(items, indent=1, default=str))
    else:
        if refs is None:
            print("cannot read running processes: every task is kept")
        report(items, cfg, pm)


if __name__ == "__main__":
    main()
