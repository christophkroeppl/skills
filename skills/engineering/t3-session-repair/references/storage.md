# How T3 Code stores threads

Seen in 0.1.18. Everything is under `~/.t3/userdata/`.

## Database: `statev2.sqlite`

WAL mode, several GB, written constantly. Open it with `sqlite3 -readonly` and filter by `thread_id`.

State is in the `orchestration_v2_projection_*` tables. Each row has a few real columns and the full object in `payload_json`. Change both, or T3 and its indexes disagree.

| Table (`…projection_`) | Holds |
|---|---|
| `threads` | title, project, model, `handoff`, `limitRecovery`, `settledOverride`, `snoozedUntil`, `lineage` (fork or subagent parent) |
| `runs` | one row per turn: `ordinal`, `status`, which provider thread ran it, `rootNodeId` |
| `nodes` | steps of a run; the root node carries the run's status too |
| `provider_threads` | one per provider session: `nativeThreadRef.nativeId` is the Claude session ID; `first/last_run_ordinal` |
| `provider_sessions` | `stopped`, `ready` or `running` |
| `checkpoints` | file snapshots per run |
| `messages`, `turn_items` | what the window shows |

A provider switch creates a second provider thread. The first one and its session stay as they were, which is why going back works.

`orchestration_events` is the event log. Old events are pruned, so state cannot be rebuilt from it. Direct edits write no event.

**Why dropped runs must be `rolled_back`:** T3 hides their turns and does not hand their prompts to the model again. Failed runs that stay as they are can come back with the next message.

**Backup of the whole database:** `sqlite3 statev2.sqlite "VACUUM INTO 'copy.sqlite'"`. `.backup` may never finish on a busy server. Then `pragma quick_check` on the copy.

## Claude transcripts

`~/.claude/projects/<folder with / as ->/<session id>.jsonl`, one JSON object per line, only ever appended. `memory/` beside it is Claude's memory for that folder.

A turn starts with `{"type":"queue-operation","operation":"enqueue","content":"<prompt>","timestamp":…}`. Cutting the file at the start of that line gives the session as it was before the prompt. Lines without a timestamp just before it belong to the previous turn.

Cut only at a line start, only while no process has the session ID in its command line, and only after copying the file.

## Logs

`logs/server.trace.ndjson` (older: `.1`) and `desktop.trace.ndjson`: one span per line with `name`, `startTimeUnixNano`, `attributes`, `exit`. Filter by time and `exit._tag == "Failure"`; the text is in `exit.cause`. Background probes fail all the time, so match the time of the user's error.

## Reading the server code

When behaviour matters and is not described here, look it up instead of guessing:

```bash
python3 scripts/extract_server.py "/opt/T3 Code (Beta)/resources/app.asar" "$(mktemp -d)"
```

The files are minified onto few lines, so print text around a match with a small script. A `grep -o` with a wide context is very slow there. Good search words: `rolled_back`, `getCheckpointRollbackContext`, `departed`, `limitRecovery`, `OrchestratorThreadMovedError`.

## Trying something new

Make a `VACUUM INTO` copy, copy the transcripts beside it, and run against those with `--db` and `--claude`. On btrfs and XFS `cp --reflink=auto` makes more copies free. Let someone else review the plan before you touch the live database; what they should look for is state the edit forgot, not style.
