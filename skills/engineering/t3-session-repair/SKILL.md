---
name: t3-session-repair
description: Repair or edit T3 Code thread sessions directly in T3's database and Claude's transcript files. Take a thread back to an earlier run, undo an accidental provider or model switch, unblock a thread that T3 says has moved to another machine, drop failed or junk turns, and find a thread's runs, session ID or transcript. Use when the user wants a T3 thread reverted, rewound, restored, unblocked or hand-edited, or when T3's own "Edit from here" button is missing, even if they only say "put the thread back to how it was before".
---

# T3 session repair

A T3 thread lives in two places that must agree: rows in T3's SQLite database, and the provider's own session file (for Claude a JSONL transcript). Editing only one leaves a thread that shows one history and remembers another.

Checked against T3 Code 0.1.18 on Linux with Claude threads. On another version, compare with the server code first ([references/storage.md](references/storage.md)).

## Try the normal way first

- **"Edit from here" in the T3 app** does the same as `rewind` below. Use it if the button is there. It was missing on threads that had switched provider or moved away. Choose chat only: "Revert files too" can undo other threads' work in the same folder.
- **Model, effort, title, settle, snooze:** use the T3 tools, no database edit.

## Look

```bash
S=<this skill>/scripts/t3_session.py
python3 $S show "part of the title"
python3 $S show <thread id> --runs 20
```

`show` only reads. It prints the runs with their provider and prompt, the session ID, the transcript path, and what blocks the thread: `handoff` (`departed` = T3 refuses messages) and `limitRecovery` (`autoResume` = T3 starts it by itself at the reset).

Pick the last run to keep: the last one with real work, not the last one that finished. Read the turns after it (`t3_thread_read`) and note results that came in there, because the rewind removes them from the model's memory.

## Rewind

```bash
python3 $S rewind <thread id> --keep 225 --model claude-opus-5-5 --effort high            # dry run
python3 $S rewind <thread id> --keep 225 --model claude-opus-5-5 --effort high --apply
python3 $S undo ~/.t3/session-repair/<backup> --apply
```

It marks the later runs `rolled_back`, sets their checkpoints to `stale`, points the thread back at its Claude session, clears `handoff` and `limitRecovery`, and cuts the transcript right before the first dropped prompt. It saves the old rows and transcript first. `--keep 0` is for a fork that has no real runs of its own.

To work on a copy, add `--db <copy.sqlite> --claude <folder holding the project folders>` after the command. Everything, backup included, then stays beside the copy.

It refuses if the thread is working, its session is open, a move is pending, or the cut point is not certain. These refusals protect the transcript: a live Claude process ignores the cut and then writes at its old position. Wait and try again instead of working around them.

- **T3 keeps running.** It reads threads from the database on each command. Stopping it would also kill every other thread, possibly the one you are in.
- **Several threads:** do the least important one first, bring it back completely, then the next.
- **Never copy an old database file over the live one.** All other threads have kept writing to it.
- Git and files are not touched. Check separately whether the folder matches the history.

## Bring the thread back

1. `t3_thread_configure` with the model and effort. This also makes T3 write the corrected thread as a normal event, so open windows notice it.
2. `t3_thread_read`: the last shown turn is the kept run. The status stays `rolled_back` until the next turn; that is normal.
3. `t3_thread_organize` `unsettle` if it was settled.
4. `t3_thread_send` a briefing: what was undone, which folder to work in, every result from the dropped turns that still matters, what is still open, and that the message itself approves no merge, push or deploy.
5. Check the answer: it should know things from before the cut. The transcript file must have grown, not a new one appeared.

If the window still looks blocked, the user should reload T3.

Without T3 tools, or after repairing a copy, give the user these steps and the finished briefing text. If you changed something, also give them the undo command that `rewind` printed.

For tables, fields, transcript format and how to read T3's server code: [references/storage.md](references/storage.md).
