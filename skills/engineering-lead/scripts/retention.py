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
  expired    a file in the archive past archive_days; the index and the summaries stay
  keep       protected, with the reason: an active or unclear task, an open incident or RCA,
             incident evidence, a task an open task refers to, its branch still existing,
             a PR/MR not merged or closed (or not checkable), a path a running process names,
             uses as its folder, or holds open, a keep mark, a lesson log, the top-level state,
             a checkout with uncommitted, unpushed, or stashed work, anything it cannot decide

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
import time

DEFAULTS = {
    "keep_days": 14,
    "size_cap_mb": 1024,
    "archive_days": 90,
    "recent_hours": 24,
    "lesson_log": ["retros.md"],
    "temp": ["*.watched", "*.pid", "*port-forward*.log", "*.tmp"],
    "snapshots": ["state-*.md"],
    "keep": ["*incident*", "*rca*"],
    "duplicate_min_kb": 1024,
    "pr_state_cmd": "",
}
PR_REF = re.compile(r"(?<![\w&/])[#!](\d+)\b")
DONE_PR_STATES = ("merged", "closed")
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


def unquote(value):
    q = value[:1]
    if len(value) >= 2 and q in "\"'" and value[-1] == q and q not in value[1:-1]:
        return value[1:-1]
    return value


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
                cfg[key].append(unquote(item.group(1).strip()))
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
                cfg[key] = unquote(value)
    return cfg


def local_date(ts=None):
    """A date in the machine's local time zone."""
    now = dt.datetime.now().astimezone()
    return (
        dt.datetime.fromtimestamp(ts, tz=now.tzinfo) if ts is not None else now
    ).date()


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
    """Paths running processes use: arguments (resolved against the process's working folder),
    working folders, and open files. None when they cannot all be read: no /proc, or a process of
    this user whose open files cannot be listed."""
    if not os.path.isdir("/proc"):
        return None
    refs = Refs()
    uid = os.getuid()
    for pid in os.listdir("/proc"):
        if not pid.isdigit() or int(pid) == os.getpid():
            continue
        base = f"/proc/{pid}"
        try:
            own = os.stat(base).st_uid == uid
            with open(f"{base}/cmdline", "rb") as f:
                args = [
                    a.decode("utf-8", "replace") for a in f.read().split(b"\0") if a
                ]
            cwd = os.readlink(f"{base}/cwd")
            fds = [os.readlink(f"{base}/fd/{fd}") for fd in os.listdir(f"{base}/fd")]
        except FileNotFoundError:
            continue  # the process ended
        except OSError:
            if own:
                refs.opaque.append(comm(base))
            continue  # another user's process: it cannot write to this user's files anyway
        refs.append(cwd)
        refs.extend(fds)
        for arg in args:
            refs.append(arg)
            for part in re.split(r"[=\s]", arg):
                if part and not os.path.isabs(part) and os.sep in part:
                    refs.append(os.path.normpath(os.path.join(cwd, part)))
    return refs


class Refs(list):
    """Paths in use, plus the names of this user's processes that could not be inspected."""

    def __init__(self):
        super().__init__()
        self.opaque = []


def comm(base):
    try:
        with open(f"{base}/comm", encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return "?"


def recent_unsure(path, refs, cfg):
    """While some process cannot be inspected, a recently written file may be one it holds open."""
    if refs is None or not refs.opaque:
        return False
    return time.time() - os.lstat(path).st_mtime < cfg["recent_hours"] * 3600


def referenced(path, refs):
    """True when a process argument, working folder, or open file is the path, inside it, or mentions it."""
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
    is_closed = status.startswith("closed")
    if closed_line and not is_closed:
        status = "unsure: a CLOSED line without status: closed"
    elif is_closed and not closed_line:
        status = "unsure: status: closed without a CLOSED line"
    elif is_closed:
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
        ["git", "--no-optional-locks", "-C", path, *args],
        capture_output=True,
        text=True,
        check=False,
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
    if os.path.isdir(os.path.join(path, ".git")):
        stash = git(path, "stash", "list")
        if stash.returncode or stash.stdout.strip():
            return "it has stashed changes"
    return None


def dependency_problem(name, path, text, open_texts, pm, cfg):
    """Why a closed task is still needed elsewhere, or None."""
    word = re.compile(rf"(?<![\w-]){re.escape(name)}(?![\w-])")
    for other, other_text in open_texts.items():
        if word.search(other_text):
            return f"the open task {other} refers to it"
    repo = os.path.dirname(pm)
    for branch in re.findall(r"^\s*[-*]?\s*branch:\s*([\w./-]+)", text, re.MULTILINE):
        found = git(
            repo,
            "for-each-ref",
            "--format=%(refname)",
            f"refs/heads/{branch}",
            f"refs/remotes/*/{branch}",
        )
        if found.returncode == 0 and found.stdout.strip():
            return f"its branch {branch} still exists"
    closed_line = re.search(r"^CLOSED\b.*$", text, re.MULTILINE).group(0)
    declared = set(PR_REF.findall(closed_line))
    refs = sorted(set(PR_REF.findall(text)), key=int)
    unchecked = [r for r in refs if r not in declared]
    if not cfg["pr_state_cmd"]:
        if unchecked:
            return f"PR/MR {unchecked[0]} is not on the CLOSED line and pr_state_cmd is not set: unsure"
        return None
    for ref in refs:
        out = subprocess.run(
            cfg["pr_state_cmd"].replace("{n}", ref),
            shell=True,
            capture_output=True,
            text=True,
            check=False,
            cwd=repo,
        )
        state = out.stdout.strip().lower()
        if out.returncode or state not in DONE_PR_STATES:
            return f"PR/MR {ref} is {state or 'unreadable'}"
    return None


def lesson_log(path, pm, cfg):
    """True for a configured lesson log, or a file of the same name at any depth."""
    rel = os.path.relpath(path, pm)
    return rel in cfg["lesson_log"] or os.path.basename(path) in {
        os.path.basename(p) for p in cfg["lesson_log"]
    }


def keep_marked(path, pm, cfg):
    rel = os.path.relpath(path, pm)
    name = os.path.basename(path)
    if any(fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(name, p) for p in cfg["keep"]):
        return True
    if lesson_log(path, pm, cfg):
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

    protected = set(ALWAYS_KEEP)
    tasks = []
    for name in sorted(os.listdir(pm)):
        path = os.path.join(pm, name)
        if os.path.islink(path):
            add("keep", path, "a symlink: not followed")
        elif name in protected or lesson_log(path, pm, cfg):
            add(
                "keep", path, "protected (lesson log, top-level state, config, archive)"
            )
        elif keep_marked(path, pm, cfg):
            add("keep", path, "marked keep")
        elif refs is not None and referenced(path, refs):
            add("keep", path, "a running process uses it")
        elif os.path.isfile(path):
            if any(fnmatch.fnmatch(name, p) for p in cfg["temp"]):
                if recent_unsure(path, refs, cfg):
                    add("keep", path, "recent, and a process could not be inspected")
                else:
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

    states = {name: read_state(path) for name, path in tasks}
    open_texts = {n: st[2] for n, st in states.items() if st[0] not in (None, "closed")}
    add_expired(add, pm, cfg, today)
    for name, path in tasks:
        if not os.listdir(path):
            add("temp", path, "empty task folder")
            continue
        status, closed, text = states[name]
        if status is None:
            if os.path.isfile(os.path.join(pm, "archive", f"{name}.md")):
                add("keep", path, "archived; evidence kept in place")
            else:
                add(
                    "keep",
                    path,
                    "no state.md: unsure; close it with a CLOSED line first",
                )
            continue
        if status != "closed":
            add("keep", path, f"task status: {status}")
            continue
        if open_incident(text):
            add("keep", path, "an incident or RCA is still open")
            continue
        needed = dependency_problem(name, path, text, open_texts, pm, cfg)
        if needed:
            add("keep", path, needed)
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
        kept = kept_inside(path, pm, cfg)
        for dirpath, dirs, files in os.walk(path):
            if ".git" in dirs or ".git" in files:
                dirs[:] = []  # a checkout's files belong to its repository
                continue
            dirs[:] = [d for d in dirs if os.path.join(dirpath, d) not in kept]
            for f in files:
                if os.path.join(dirpath, f) in kept:
                    continue
                if any(fnmatch.fnmatch(f, p) for p in cfg["temp"]):
                    if recent_unsure(os.path.join(dirpath, f), refs, cfg):
                        add(
                            "keep",
                            os.path.join(dirpath, f),
                            "recent, and a process could not be inspected",
                        )
                        continue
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
                kept=kept,
            )
            continue
        stuck = [(c, checkout_problem(c)) for c in checkouts(path)]
        stuck = [(c, why) for c, why in stuck if why]
        if stuck:
            add("keep", path, f"checkout {stuck[0][0]}: {stuck[0][1]}")
            continue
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


def add_expired(add, pm, cfg, today):
    """Files in the archive past archive_days, except the index, the summaries, and keep marks."""
    archive = os.path.join(pm, "archive")
    if not os.path.isdir(archive):
        return
    for root, dirs, files in os.walk(archive):
        dirs[:] = [d for d in dirs if not keep_marked(os.path.join(root, d), pm, cfg)]
        for f in files:
            p = os.path.join(root, f)
            if root == archive and f.endswith(".md"):
                continue  # the index and the summaries are durable
            if os.path.islink(p) or keep_marked(p, pm, cfg):
                continue
            age = (today - local_date(os.path.getmtime(p))).days
            if age >= cfg["archive_days"]:
                add(
                    "expired",
                    p,
                    f"archived {age} days ago (archive_days {cfg['archive_days']})",
                )


def add_duplicates(items, pm, cfg):
    """Large copies inside closed tasks that stay for now, of a file found elsewhere in the task folder.

    Any copy may be the original, a protected one included; only a copy inside such a task and
    not marked keep is removed, and at least one copy always stays.
    """
    dedupable = [i for i in items if i.get("dedupe")]
    archived = [i["path"] for i in items if i["class"] == "archive" and i["ready"]]
    skip = archived + [
        i["path"] for i in items if i["class"] in ("temp", "snapshot", "expired")
    ]
    skip.append(os.path.join(pm, "archive"))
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
    never = set(ALWAYS_KEEP) | {os.path.basename(p) for p in cfg["lesson_log"]}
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


def report(items, cfg, pm, refs):
    order = ("temp", "expired", "snapshot", "archive", "keep")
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
    if refs is not None and refs.opaque:
        names = ", ".join(sorted(set(refs.opaque)))
        print(
            f"could not inspect: {names}; temporary files written in the last "
            f"{cfg['recent_hours']} hours are kept"
        )
    total = size_of(pm)
    freed = sum(
        i["size"]
        for i in items
        if i["class"] in ("temp", "expired") or (i["class"] == "archive" and i["ready"])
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
    failed = done = 0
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
            elif item["class"] in ("temp", "expired"):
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
            done += 1
        except (OSError, RuntimeError) as err:
            failed += 1
            print(f"failed {show(path)}: {err}")
    if not done and not failed:
        print("nothing to do")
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
See the lesson log: {", ".join(cfg["lesson_log"])}.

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
        report(items, cfg, pm, refs)


if __name__ == "__main__":
    main()
