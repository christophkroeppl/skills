# Move errors and what they mean

T3 may show an old error again. Compare the time in the logs (`~/.t3/userdata/logs/server.trace.ndjson`, spans with `handoff` or `clone` in the name) before you fix something twice.

| Message | Cause | Fix |
|---|---|---|
| `git rev-parse failed` | The project root is a bare repository or not a checkout | `t3_project_update`: point the project at a worktree, e.g. `<repo>/develop` |
| `The unpushed work is … MiB, over the 50 MiB a handoff carries` | Usually large untracked files, not commits | `git status --porcelain -uall`, `git ls-files --others --exclude-standard`. Ignore them in `.git/info/exclude` and **note the line**, so it can be removed if the move is undone |
| `Host key verification failed` while cloning | The target has no `known_hosts` entry for the Git host | Take GitHub's keys from its API, not from the network: `gh api meta --jq '.ssh_keys[]' \| sed 's/^/github.com /' >> ~/.ssh/known_hosts` |
| `could not read Username … terminal prompts disabled` | No HTTPS login for T3's server process | `gh auth login`, `gh auth setup-git` |
| `early EOF`, `invalid index-pack output` | The clone was interrupted | Clone by hand in a terminal and register the folder |
| `The repository was not cloned. Retry the clone first.` | T3 remembers the failed clone and blocks **every thread** of the project | Retry the clone once, then check the project root: the retry can create a second clone and point the project there. Set it back with `t3_project_update` |
| `Workspace … already belongs to project …` | An older project entry has this folder | Use that project, don't create another |
| `Background subagents are still working in this thread` | Queued or running children, also ones that continue after a restart | Wait, or have the parent thread `task_cancel` them |
| Thread refuses messages, says it moved | `handoff: departed` on the source | Work in the moved copy, or take the move back with `t3-session-repair` |
| Moved thread knows nothing | It was a fork without runs of its own | Brief it with a link to the original, or move the original |
| `You've hit your … limit` right after arriving | The automatic first message used the target's quota | T3 resumes at the reset; snooze it if it must not |

Folder names are case-sensitive: `~/projects` and `~/Projects` become two clones. T3's setting for new projects decides which one it uses.
