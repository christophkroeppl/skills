import json
import os
import sqlite3
import sys

out = sys.argv[1]
os.makedirs(f"{out}/claude/-srv-shop", exist_ok=True)
c = sqlite3.connect(f"{out}/statev2.sqlite")
P = "orchestration_v2_projection_"
c.executescript(f"""
create table {P}threads (thread_id text primary key, project_id text not null, title text not null, default_provider text not null, runtime_mode text not null, interaction_mode text not null, active_provider_thread_id text, created_at text not null, updated_at text not null, archived_at text, deleted_at text, payload_json text not null, provider_instance_id text, fork_run_ids_json text);
create table {P}runs (run_id text primary key, thread_id text not null, ordinal integer not null, provider text not null, provider_thread_id text, status text not null, requested_at text not null, completed_at text, payload_json text not null, provider_instance_id text, model_anchor integer not null default 0);
create table {P}nodes (node_id text primary key, thread_id text not null, run_id text, parent_node_id text, root_node_id text not null, kind text not null, status text not null, provider_thread_id text, provider_turn_id text, runtime_request_id text, checkpoint_scope_id text, started_at text, completed_at text, payload_json text not null);
create table {P}provider_threads (provider_thread_id text primary key, thread_id text, owner_node_id text, provider text not null, provider_session_id text, status text not null, first_run_ordinal integer, last_run_ordinal integer, updated_at text not null, payload_json text not null, driver text, provider_instance_id text);
create table {P}provider_sessions (provider_session_id text primary key, thread_id text, provider text not null, status text not null, model text, updated_at text not null, payload_json text not null, driver text, provider_instance_id text);
create table {P}provider_turns (provider_turn_id text primary key, thread_id text not null, provider_thread_id text not null, node_id text not null, run_attempt_id text, ordinal integer not null, status text not null, started_at text, completed_at text, payload_json text not null);
create table {P}checkpoints (checkpoint_id text primary key, thread_id text not null, scope_id text not null, run_id text, node_id text not null, parent_checkpoint_id text, ordinal_within_scope integer not null, app_run_ordinal integer, status text not null, captured_at text not null, payload_json text not null);
create table {P}messages (message_id text primary key, thread_id text not null, run_id text, node_id text, role text not null, streaming integer not null, created_at text not null, updated_at text not null, payload_json text not null, search_text text, cjk_bigrams text);
""")


def put(table, **row):
    row = {k: json.dumps(v) if k == "payload_json" else v for k, v in row.items()}
    c.execute(f"insert into {P}{table} ({','.join(row)}) values ({','.join('?' * len(row))})", list(row.values()))


def thread(tid, title, turns, session, extra):
    path = open(f"{out}/claude/-srv-shop/{session}.jsonl", "w")
    log = lambda **line: path.write(json.dumps(line) + "\n")
    providers = {"claudeAgent": f"pt:{tid}:claude", "opencode": f"pt:{tid}:opencode"}
    for n, (driver, status, when, prompt, answer) in enumerate(turns, 1):
        run, node = f"run:{tid}:{n}", f"node:{tid}:{n}"
        put("runs", run_id=run, thread_id=tid, ordinal=n, provider=driver, provider_thread_id=providers[driver], status=status,
            requested_at=when, completed_at=when, provider_instance_id=driver,
            payload_json={"id": run, "ordinal": n, "status": status, "requestedAt": when, "completedAt": when, "rootNodeId": node})
        put("nodes", node_id=node, thread_id=tid, run_id=run, root_node_id=node, kind="root", status=status, completed_at=when,
            payload_json={"id": node, "status": status, "completedAt": when})
        put("checkpoints", checkpoint_id=f"cp:{tid}:{n}", thread_id=tid, scope_id=f"scope:{tid}", run_id=run, node_id=node,
            ordinal_within_scope=n, app_run_ordinal=n, status="ready", captured_at=when, payload_json={"runId": run, "status": "ready"})
        for role, text in (("user", prompt), ("assistant", answer)):
            put("messages", message_id=f"{run}:{role}", thread_id=tid, run_id=run, role=role, streaming=0, created_at=when,
                updated_at=when, payload_json={"text": text, "role": role})
        if driver == "claudeAgent":
            log(type="queue-operation", operation="enqueue", timestamp=when, content=prompt)
            log(type="queue-operation", operation="dequeue", timestamp=when)
            log(type="user", uuid=f"{run}:u", timestamp=when, message={"role": "user", "content": prompt})
            log(type="assistant", uuid=f"{run}:a", timestamp=when, message={"role": "assistant", "content": [{"type": "text", "text": answer}]})
            log(type="tools-used")
    path.close()
    for driver in {t[0] for t in turns}:
        used = [n for n, t in enumerate(turns, 1) if t[0] == driver]
        native = session if driver == "claudeAgent" else "ses_demo"
        put("provider_sessions", provider_session_id=f"ps:{tid}:{driver}", thread_id=tid, provider=driver, status="stopped",
            updated_at=turns[-1][2], payload_json={}, driver=driver, provider_instance_id=driver)
        put("provider_threads", provider_thread_id=providers[driver], thread_id=tid, provider=driver, provider_session_id=f"ps:{tid}:{driver}",
            status="idle", first_run_ordinal=used[0], last_run_ordinal=used[-1], updated_at=turns[-1][2], driver=driver, provider_instance_id=driver,
            payload_json={"nativeThreadRef": {"driver": driver, "nativeId": native}, "firstRunOrdinal": used[0], "lastRunOrdinal": used[-1], "contextUsage": {"usedTokens": 9}})
    put("threads", thread_id=tid, project_id="demo", title=title, default_provider=turns[-1][0], runtime_mode="full-access", interaction_mode="default",
        active_provider_thread_id=providers[turns[-1][0]], created_at=turns[0][2], updated_at=turns[-1][2], provider_instance_id=turns[-1][0],
        payload_json={"id": tid, "title": title, "activeProviderThreadId": providers[turns[-1][0]], "providerInstanceId": turns[-1][0], **extra})


C, O = "claudeAgent", "opencode"
thread("t-checkout", "checkout page", [
    (C, "completed", "2026-03-02T09:00:00.000Z", "Build the checkout page", "Built it on branch feat-checkout."),
    (C, "completed", "2026-03-02T10:00:00.000Z", "Add the voucher field", "Added, commit 1a2b3c4."),
    (C, "completed", "2026-03-02T11:00:00.000Z", "Have a subagent run the browser tests", "Started it. I'll report when it is done."),
    (C, "failed", "2026-03-02T12:00:00.000Z", "Move this thread to the other machine, do nothing else", "You've hit your weekly limit"),
    (O, "completed", "2026-03-02T12:05:00.000Z", "Move this thread to the other machine, do nothing else", "Move proposed."),
    (C, "failed", "2026-03-02T13:00:00.000Z", "Delegated task \"Browser tests\" [completed]: 31 pass, 1 fails: voucher-expired.spec.ts shows the old price", "You've hit your weekly limit"),
], "11111111-aaaa-4bbb-8ccc-000000000001", {
    "modelSelection": {"instanceId": O, "model": "some/free-model"},
    "handoff": {"state": "departed", "handoffId": "h1", "environmentId": "env-2", "label": "other-machine", "threadId": "thread:import:1"},
    "limitRecovery": {"runId": "run:t-checkout:6", "resetAt": "2026-03-05T18:00:00.000Z", "autoResume": True}})
thread("t-checkout-copy", "checkout page mobile", [
    (C, "completed", "2026-03-02T09:30:00.000Z", "Make the checkout page work on phones", "Done on branch feat-checkout-mobile."),
], "22222222-aaaa-4bbb-8ccc-000000000002", {"modelSelection": {"instanceId": C, "model": "claude-opus-5-5"}})
c.commit()
