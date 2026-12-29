"""A tiny Git simulator: add, commit, log, push and pull."""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

DATA = Path(".minigit") / "commits.json"


def load():
    if DATA.exists():
        return json.loads(DATA.read_text(encoding="utf-8"))
    return {"staged": {}, "commits": []}


def save(repo):
    DATA.parent.mkdir(exist_ok=True)
    DATA.write_text(json.dumps(repo, indent=2), encoding="utf-8")


def add(name):
    if not Path(name).is_file():
        sys.exit(f"File not found: {name}")
    repo = load()
    repo["staged"][name] = Path(name).read_text(encoding="utf-8")
    save(repo)
    print(f"Added {name}")


def commit(message):
    repo = load()
    if not repo["staged"]:
        sys.exit("Nothing to commit. Use add first.")
    last = repo["commits"][-1] if repo["commits"] else None
    files = {**(last["files"] if last else {}), **repo["staged"]}
    new = {
        "parent": last["id"] if last else None,
        "date": datetime.now().isoformat(sep=" "),
        "message": message,
        "files": files,
    }
    text = json.dumps(new, sort_keys=True)
    new = {"id": hashlib.sha1(text.encode()).hexdigest()[:7], **new}
    repo["commits"].append(new)
    repo["staged"] = {}
    save(repo)
    print(f"Committed {new['id']}: {message}")


def log():
    for c in reversed(load()["commits"]):
        print(f"commit {c['id']}\nDate: {c['date']}\n    {c['message']}\n")


def push(folder):
    commits = load()["commits"]
    if not commits:
        sys.exit("Nothing to push.")
    remote = Path(folder)
    remote.mkdir(parents=True, exist_ok=True)
    head = remote / "HEAD"
    if head.exists() and head.read_text() not in [c["id"] for c in commits]:
        sys.exit("Push rejected: the remote has newer commits. Pull first.")
    for c in commits:
        (remote / f"{c['id']}.json").write_text(json.dumps(c, indent=2), encoding="utf-8")
    head.write_text(commits[-1]["id"])
    print(f"Pushed {len(commits)} commit(s) to {folder}")


def pull(folder):
    remote = Path(folder)
    if not (remote / "HEAD").exists():
        sys.exit("No commits found in the remote folder.")
    repo = load()
    local = [c["id"] for c in repo["commits"]]

    # Walk back from the newest remote commit to the first one
    history, commit_id = [], (remote / "HEAD").read_text()
    while commit_id:
        c = json.loads((remote / f"{commit_id}.json").read_text(encoding="utf-8"))
        history.insert(0, c)
        commit_id = c["parent"]

    ids = [c["id"] for c in history]
    if ids[:len(local)] != local:
        sys.exit("Pull stopped: local and remote histories differ.")

    old_files = repo["commits"][-1]["files"] if repo["commits"] else {}
    new_files = history[-1]["files"]
    for name, content in new_files.items():
        path = Path(name)
        if path.exists() and path.read_text(encoding="utf-8") not in (content, old_files.get(name)):
            sys.exit(f"Pull stopped: {name} has uncommitted changes.")
    for name, content in new_files.items():
        Path(name).write_text(content, encoding="utf-8")

    repo["commits"] = history
    save(repo)
    print(f"Pulled {len(history) - len(local)} new commit(s) from {folder}")


if __name__ == "__main__":
    commands = {"add": add, "commit": commit, "log": log, "push": push, "pull": pull}
    args = sys.argv[1:]
    if not args or args[0] not in commands or len(args) != (1 if args[0] == "log" else 2):
        sys.exit("Usage: mini_git.py add <file> | commit <message> | log | push <folder> | pull <folder>")
    commands[args[0]](*args[1:])