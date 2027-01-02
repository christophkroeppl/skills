#!/usr/bin/env python3
"""Inspect a T3 Code thread and take it back to an earlier run.

  t3_session.py show   <thread id | part of the title>
  t3_session.py rewind <thread id> --keep RUN [--model M] [--effort E] [--apply]
  t3_session.py undo   <backup dir> [--apply]

Options go after the command. All: --db FILE (default ~/.t3/userdata/statev2.sqlite),
--claude DIR, the folder that holds the project folders (default ~/.claude/projects).
rewind and undo are dry runs without --apply. rewind --apply first saves the old rows and the
transcript to --backups DIR (default ~/.t3/session-repair, or beside the database given with --db).
"""
import argparse
import datetime
import glob
import json
import os
import shutil
import sqlite3
import sys

P = "orchestration_v2_projection_"
KEYS = {"threads": "thread_id", "runs": "run_id", "nodes": "node_id",
        "provider_threads": "provider_thread_id", "checkpoints": "checkpoint_id"}
ACTIVE = ("queued", "preparing", "starting", "running", "waiting")


def stop(message):
    raise SystemExit(f"ABORT: {message}")


def dumps(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def moment(text):
    return datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))


def connect(path, write=False):
    if not os.path.exists(path):
        stop(f"no database at {path}")
    mode = "rw" if write else "ro"
    c = sqlite3.connect(f"file:{path}?mode={mode}", uri=True, isolation_level=None, timeout=20)
    c.row_factory = sqlite3.Row
    return c


def rows(c, table, where, *args):
    return c.execute(f"select * from {P}{table} where {where}", args).fetchall()


def transcript_of(claude, session):
    found = glob.glob(f"{glob.escape(claude)}/*/{session}.jsonl")
    return found[0] if len(found) == 1 else None


def processes_using(session):
    found = []
    for pid in filter(str.isdigit, os.listdir("/proc") if os.path.isdir("/proc") else []):
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                arguments = f.read().split(b"\0")
            if int(pid) != os.getpid() and any(session.encode() in a and len(a) < 300 for a in arguments):
                found.append(pid)
        except OSError:
            pass
    return found


def prompt_of(c, run_id):
    found = c.execute(f"select json_extract(payload_json,'$.text') from {P}messages "
                      "where run_id=? and role='user' order by created_at limit 1", (run_id,)).fetchone()
    return ((found and found[0]) or "").strip()


def find_cut(path, since):
    offset = 0
    with open(path, "rb") as f:
        for line in f:
            if b'"queue-operation"' in line:
                entry = json.loads(line)
                if (entry.get("type") == "queue-operation" and entry.get("operation") == "enqueue"
                        and entry.get("content") and moment(entry["timestamp"]) >= since):
                    return offset, entry["content"]
            offset += len(line)
    return None, None


def show(args):
    c = connect(args.db)
    found = rows(c, "threads", "thread_id=? and deleted_at is null", args.thread) or rows(
        c, "threads", "title like ? and deleted_at is null and coalesce(json_extract(payload_json,"
        "'$.lineage.relationshipToParent'),'')<>'subagent' order by updated_at desc limit 15", f"%{args.thread}%")
    if len(found) != 1:
        for t in found:
            print(t["updated_at"][:16], t["thread_id"], "|", t["title"])
        return print(f"{len(found)} threads match; give the id")
    t = found[0]
    data = json.loads(t["payload_json"])
    print(f"{t['title']}\n  id {t['thread_id']}\n  project {t['project_id']}\n  model {dumps(data.get('modelSelection'))}")
    for field in ("handoff", "limitRecovery", "settledOverride", "snoozedUntil", "lineage"):
        if data.get(field):
            print(f"  {field} {dumps(data[field])}")
    print("provider threads (> = active)")
    for p in rows(c, "provider_threads", "thread_id=? order by first_run_ordinal", t["thread_id"]):
        session = (json.loads(p["payload_json"]).get("nativeThreadRef") or {}).get("nativeId")
        path = transcript_of(args.claude, session) if p["driver"] == "claudeAgent" and session else None
        mark = ">" if p["provider_thread_id"] == t["active_provider_thread_id"] else " "
        print(f" {mark} {p['driver']} runs {p['first_run_ordinal']}-{p['last_run_ordinal']} session {session} {path or ''}")
    print(f"last {args.runs} runs")
    for r in reversed(rows(c, "runs", "thread_id=? order by ordinal desc limit ?", t["thread_id"], args.runs)):
        driver = c.execute(f"select driver from {P}provider_threads where provider_thread_id=?", (r["provider_thread_id"],)).fetchone()
        prompt = " ".join(prompt_of(c, r["run_id"]).split())[:90]
        print(f"  {r['ordinal']:>4} {r['status']:<12} {r['requested_at'][:16]} {driver[0] if driver else '-':<12} {prompt}")


def rewind(args):
    c = connect(args.db, write=args.apply)
    c.execute("begin immediate" if args.apply else "begin")
    found = rows(c, "threads", "thread_id=? and deleted_at is null and archived_at is null", args.thread)
    if not found:
        stop("no such thread (it must not be archived or deleted)")
    thread, data = found[0], json.loads(found[0]["payload_json"])
    if (data.get("handoff") or {}).get("state") not in (None, "departed", "failed"):
        stop(f"a move is still open: {data['handoff']}")
    runs = rows(c, "runs", "thread_id=? order by ordinal", args.thread)
    busy = [r["ordinal"] for r in runs if r["status"] in ACTIVE]
    if busy or rows(c, "provider_turns", "thread_id=? and status in ('starting','running','waiting')", args.thread):
        stop(f"the thread is working (runs {busy})")
    drop = [r for r in runs if r["ordinal"] > args.keep and r["status"] != "rolled_back"]
    if not drop:
        stop(f"no run after {args.keep}")
    if args.keep and args.keep not in [r["ordinal"] for r in runs]:
        stop(f"run {args.keep} does not exist")

    claude = [p for p in rows(c, "provider_threads", "thread_id=? and driver='claudeAgent'", args.thread)
              if p["owner_node_id"] is None and (p["first_run_ordinal"] or 0) <= max(args.keep, 1)]
    kept = [r["provider_thread_id"] for r in runs if r["ordinal"] == args.keep]
    chosen = [p for p in claude if p["provider_thread_id"] in kept] or claude
    if len(chosen) != 1:
        stop(f"need exactly one Claude session at run {args.keep}, found {len(chosen)}; only Claude threads are supported")
    provider, provider_data = chosen[0], json.loads(chosen[0]["payload_json"])
    session = provider_data["nativeThreadRef"]["nativeId"]
    state = c.execute(f"select status from {P}provider_sessions where provider_session_id=?", (provider["provider_session_id"],)).fetchone()
    if state and state[0] != "stopped":
        stop(f"the Claude session is {state[0]}; wait until T3 has stopped it")
    if processes_using(session):
        stop(f"processes {processes_using(session)} still use session {session}")
    path = transcript_of(args.claude, session) or stop(f"no single transcript for session {session}")

    cut = None
    dropped_here = [r for r in drop if r["provider_thread_id"] == provider["provider_thread_id"]]
    if dropped_here:
        cut, queued = find_cut(path, moment(dropped_here[0]["requested_at"]))
        prompt = prompt_of(c, dropped_here[0]["run_id"])
        if cut is not None and prompt[:60] not in queued:
            stop(f"prompt of run {dropped_here[0]['ordinal']} is not the first one queued after it; cut by hand. Found: {queued[:120]!r}")

    dropped = {r["run_id"] for r in drop}
    checkpoints = [k for k in rows(c, "checkpoints", "thread_id=? and status<>'stale'", args.thread) if k["run_id"] in dropped]
    nodes = [rows(c, "nodes", "node_id=?", json.loads(r["payload_json"])["rootNodeId"])[0] for r in drop]
    print(f"{thread['title']}: keep runs up to {args.keep}")
    for r in drop:
        print(f"  drop run {r['ordinal']} {r['status']}: {' '.join(prompt_of(c, r['run_id']).split())[:90]}")
    print(f"  session {session}: " + ("transcript stays as it is" if cut is None else f"cut {os.path.getsize(path)} -> {cut} bytes"))
    print(f"  handoff {(data.get('handoff') or {}).get('state')}, auto-resume {bool((data.get('limitRecovery') or {}).get('autoResume'))}: both cleared")
    if not args.apply:
        return print("dry run, nothing changed")

    backups = args.backups or os.path.join(os.path.dirname(args.db) if args.db != DEFAULT_DB else os.path.expanduser("~/.t3"), "session-repair")
    backup = os.path.join(os.path.abspath(backups), datetime.datetime.now().strftime("%Y%m%d-%H%M%S-") + session[:8])
    os.makedirs(backup, mode=0o700)
    shutil.copy2(path, os.path.join(backup, "transcript.jsonl"))
    before = {"threads": [thread], "provider_threads": [provider], "runs": drop, "nodes": nodes, "checkpoints": checkpoints}
    with open(os.path.join(backup, "before.json"), "w") as f:
        json.dump({"db": args.db, "thread": args.thread, "last_run": runs[-1]["ordinal"], "session": session,
                   "transcript": path, "cut": cut, "rows": {k: [dict(r) for r in v] for k, v in before.items()}}, f)

    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

    def save(table, row, payload, **columns):
        columns["payload_json"] = dumps(payload)
        names = ", ".join(f"{k}=?" for k in columns)
        c.execute(f"update {P}{table} set {names} where {KEYS[table]}=?", (*columns.values(), row[KEYS[table]]))

    for table, changed in (("runs", drop), ("nodes", nodes)):
        for row in changed:
            save(table, row, {**json.loads(row["payload_json"]), "status": "rolled_back", "completedAt": now},
                 status="rolled_back", completed_at=now)
    for row in checkpoints:
        save("checkpoints", row, {**json.loads(row["payload_json"]), "status": "stale"}, status="stale")
    last = args.keep or None
    provider_data.update(lastRunOrdinal=last, contextUsage=None, updatedAt=now)
    save("provider_threads", provider, provider_data, last_run_ordinal=last, updated_at=now)
    data.pop("handoff", None)
    data.pop("limitRecovery", None)
    instance = provider["provider_instance_id"] or "claudeAgent"
    selection = data.get("modelSelection") or {}
    same = selection.get("instanceId") == instance
    model = args.model or (selection.get("model") if same else None) or stop("the thread is on another provider now; pass --model")
    selection = {"instanceId": instance, "model": model, "options": selection.get("options", []) if same else []}
    if args.effort:
        selection["options"] = [o for o in selection["options"] if o["id"] != "effort"] + [{"id": "effort", "value": args.effort}]
    data.update(activeProviderThreadId=provider["provider_thread_id"], providerInstanceId=instance, modelSelection=selection, updatedAt=now)
    save("threads", thread, data, active_provider_thread_id=provider["provider_thread_id"], default_provider=provider["provider"],
         provider_instance_id=instance, updated_at=now)
    c.execute("commit")
    if cut is not None:
        os.truncate(path, cut)
    print(f"applied; undo with: python3 {os.path.abspath(__file__)} undo {backup} --apply")


def undo(args):
    with open(os.path.join(args.backup, "before.json")) as f:
        saved = json.load(f)
    db = args.db if args.db != DEFAULT_DB else saved["db"]
    c = connect(db, write=args.apply)
    c.execute("begin immediate" if args.apply else "begin")
    last = c.execute(f"select max(ordinal) from {P}runs where thread_id=?", (saved["thread"],)).fetchone()[0]
    if last != saved["last_run"]:
        stop(f"the thread has new runs ({saved['last_run']} -> {last}); going back would lose them")
    if processes_using(saved["session"]):
        stop("a process still uses the session")
    for table, old in saved["rows"].items():
        for row in old:
            print(f"  restore {table} {row[KEYS[table]]}")
            if args.apply:
                names = ", ".join(f"{k}=?" for k in row)
                c.execute(f"update {P}{table} set {names} where {KEYS[table]}=?", (*row.values(), row[KEYS[table]]))
    if not args.apply:
        return print("dry run, nothing changed")
    c.execute("commit")
    shutil.copy2(os.path.join(args.backup, "transcript.jsonl"), saved["transcript"])
    print("restored")


DEFAULT_DB = os.path.expanduser("~/.t3/userdata/statev2.sqlite")


def main():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--db", default=DEFAULT_DB)
    common.add_argument("--claude", default=os.path.expanduser("~/.claude/projects"))
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(required=True)
    s = commands.add_parser("show", parents=[common])
    s.add_argument("thread")
    s.add_argument("--runs", type=int, default=12)
    s.set_defaults(run=show)
    r = commands.add_parser("rewind", parents=[common])
    r.add_argument("thread")
    r.add_argument("--keep", type=int, required=True, help="last run to keep; 0 for a fork without runs of its own")
    r.add_argument("--model")
    r.add_argument("--effort")
    r.add_argument("--backups")
    r.add_argument("--apply", action="store_true")
    r.set_defaults(run=rewind)
    u = commands.add_parser("undo", parents=[common])
    u.add_argument("backup")
    u.add_argument("--apply", action="store_true")
    u.set_defaults(run=undo)
    args = parser.parse_args()
    args.db, args.claude = os.path.abspath(args.db), os.path.abspath(args.claude)
    args.run(args)


if __name__ == "__main__":
    sys.exit(main())
