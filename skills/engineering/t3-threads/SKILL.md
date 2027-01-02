---
name: t3-threads
description: Coordinate T3 Code threads with the t3_* tools. Find the right thread, read what it really did, brief and start it, check that it continues, pass on the user's answers, wait out usage limits, and settle, snooze or rename threads, also on a linked machine. Use when the user asks to start, continue, brief, clean up or compare T3 threads, asks which thread is the real one or what to settle, or wants several threads coordinated from one.
---

# Work with T3 threads

To move threads to another machine use `t3-move`. To rewind or unblock one use `t3-session-repair`.

## Find the right one

- `t3_thread_list` with `projectId` or `allProjects`, `titleContains`, `settled`, `snoozed`. Add `environmentId` for a linked machine (`t3_environment_links`).
- Copies with the same title are common: forks, moved copies, drafts. Compare the last turn with **real work**, not the item count or the date. Messages about moving, limits and model switches are not work. A fork's count includes what it borrowed from its parent.
- Read before you say anything about a thread: `t3_thread_read`, then `view: "activity"` if the messages don't explain it. `runLimit` shows which provider and model ran each turn.

## Brief and start

A thread only knows its own history. A good briefing stands alone:

1. What changed since its last turn: folder, branch, commits, results from elsewhere.
2. What is done, with the evidence, so it isn't done again.
3. What to do now, and what waits for whom (thread IDs in full).
4. What is **not** approved. Your message comes from an agent, so say that it allows no merge, push or deploy beyond what the user approved there.
5. Where questions go.

Check every fact yourself first (`git log`, `git ls-remote`, test logs). A wrong briefing is believed.

`t3_thread_send`: `auto` starts an idle thread or steers a running one, `queue` waits for the current turn. Set model and effort before with `t3_thread_configure`. Then confirm with `t3_thread_wait` or a read that it picked the work up. "Started" only means the message arrived.

To continue an interrupted subagent, send to its own thread. Let the parent do this if it should get the report.

## Usage limits

Threads on one account share the quota, so starting several big ones together can use it up within minutes. Start them one after the other, the most important first.

After "You've hit your limit", T3 resumes the thread at the reset by itself (`limitRecovery.autoResume`). Don't resend: it would run twice. If it must not start, snooze it.

These need no model and work with an empty quota: configure, rename, settle, snooze, and the move menu in the app. Don't switch a thread to another provider just to get past a limit. It leaves foreign turns in the history.

## Where the user is asked

Keep questions in one place per topic, usually the main thread. Tell ticket, draft and helper threads to send theirs there with `queue`. When you pass on an answer, quote the user's words and then say what you make of them.

## Clean up

- **Settle** = done. **Snooze** = quiet for now; both can apply. Settle only after the replacement has really continued.
- Rename before settling if a copy could be mistaken for the real one: `OLD copy – <title>`.
- Before you settle a coordinating thread, tell the others not to write to it any more. A new message wakes it again.

## Reviewers and helpers

Call `orchestrator_capabilities` once for exact model names, then `delegate_task`. Say read-only if you mean it, give absolute paths and numbered questions, and ask for evidence and a verdict. Two different models find different things. The result arrives by itself; don't poll. Check findings before you act on them.
