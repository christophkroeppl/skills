# skills

Skills for agentic engineering & productvity.

Grouped by category under `skills/`:

- **Engineering** (`engineering/`) — worktrunk worktrees & workz isolation (wt) & project management based on kepanoph.
- **T3 Code** (`engineering/t3-*`) — coordinate threads (t3-threads), move them between machines (t3-move) & rewind or unblock them in T3's database (t3-session-repair).
- **Productivity** (`productivity/`) — obsidian vault instructions (kepanoph).
- **System** (`system/`) — restart or unblock GNOME Shell without losing the session (fix-gnome).

## Installation

For all agents:

```
bunx skills add christophkroeppl/skills
pnpx skills add christophkroeppl/skills
npx  skills add christophkroeppl/skills
```

Only some skills, from the `develop` branch, for your whole user account:

```
bunx skills add christophkroeppl/skills#develop -g -s 't3-*'
```

### Hermes specific

```
hermes skills install christophkroeppl/skills/engineering/wt    # worktrunk & workz skill
hermes skills install christophkroeppl/skills                   # all of them
```

### As plugins
ToDo

## Layout

```
skills/
  <category>/
    <skill-name>/
      SKILL.md        required: frontmatter + the instructions
      references/     optional: detail too long to keep in context
      scripts/        optional: executable helpers
      templates/      optional: files the skill fills in
      evals/          optional: test cases (run with `claude plugin eval .`)
```

