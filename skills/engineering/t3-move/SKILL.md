---
name: t3-move
description: Move T3 Code threads or projects from one machine to another, or repair a move that failed. Covers what a moved thread loses, preparing the repo on the other machine, .env files and Claude memory, and what T3's move errors mean ("git rev-parse failed", "over the 50 MiB a handoff carries", "Host key verification failed", "Background subagents are still working", "The repository was not cloned"). Use whenever the user wants T3 threads, sessions or a project on their other computer, server or laptop, or says a moved thread is empty, blocked or broken.
---

# Move T3 threads between machines

A move copies less than people expect, and the original is blocked afterwards. Say so before the first one.

## What arrives

| | |
|---|---|
| Written messages | Yes, as imported history. The model gets a shortened version. |
| Tool calls and their output | No |
| History a fork borrowed from its parent | **No.** A fork that never ran arrives empty. |
| Subagent sessions | No. Readable from the target while the source is online (`t3_thread_read` with `environmentId`), not resumable there. |
| `.env`, dependencies, databases, Claude memory | No |
| The original thread | Stays, but refuses messages (`handoff: departed`) |

A moved thread also **starts by itself** ("Continue where it left off") and uses the target's quota. If it should wait, stop it and snooze it at once.

**Often better:** leave the thread where it is and start a new one on the other machine with a good briefing and a link to the old thread. Nothing gets blocked and there is no half history. Recommend this when the thread is long, has running subagents, or the user only wants to work there from now on.

## Before the first move

1. `t3_environment_links`. Missing machine: `t3_environment_link`.
2. List the project's threads without subagents. Agree with the user which ones move. An `@name` is usually the project, not a group.
3. Back up the project folder on the source, `.env` files included, and compare checksums.
4. Push all branches, after a check for secrets. Worktrees must be clean: untracked files travel with the move.
5. Let subagents finish, or stop them. Only the thread that started a subagent can cancel it.
6. **Target repo:** clone it yourself and check `ssh -T git@github.com` and `gh auth status` there, before T3 tries.
7. **Project root on both sides** must be a real checkout, not a bare repository. With worktrees inside a bare repo, point the T3 project at one of them (`t3_project_update`).
8. Copy `.env` files and Claude memory: [references/copy-files.md](references/copy-files.md).

Then move **one small thread**, check it, and only then the rest. Check: item count, last real message, model, folder.

The user starts a move from the thread's menu. That needs no model turn, so it works with an exhausted quota. `t3_thread_handoff` has to be called by the moving thread itself and then needs the user's OK.

**Never switch a thread to another provider just to get it moved.** The switch stays in its history, and T3's rewind button can disappear.

## After a move

A moved thread runs in a T3 worktree under `~/.t3/worktrees/` without `.env` or dependencies. Brief it: the real folder, to ignore move messages in its history, what is unfinished, and where its old subagents can be read.

## If it fails

Look up the message in [references/errors.md](references/errors.md). To take back a move, use the `t3-session-repair` skill on the source, then rename and settle the copies on the target so nobody continues them by mistake.
