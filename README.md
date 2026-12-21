# agent-engineering-roles

An [Agent Skill](https://agentskills.io) that turns the coding agent you run it in into the **Lead** of a
small engineering crew. Give it a story or issue; it asks until it is 95% sure what "done" means, writes a
plan (functional and non-functional requirements, acceptance criteria, crew), opens it in
Plannotator for review if you have it, and then starts only the roles the task
needs, all working in **one shared git worktree**.

| Role | Does | Model tier |
|---|---|---|
| Lead | understands the task, plans, picks and coordinates the crew, routes bugs to the implementer | yours |
| Architect | architecture, design patterns, clean code, coding standards; plans or reviews the design | top (e.g. Fable) |
| Implementer | writes the code with unit, integration and end-to-end tests; the only role that edits code | strong |
| Tester | tests code, functionality, UI, APIs and workers against the acceptance criteria; reports bugs | standard |
| Performance tester | Web Vitals, API latency, database and queue performance, against a baseline | standard |
| Code reviewer | reviews the diff for bugs and issues | strong |
| Security reviewer | OWASP Top 10, API Security Top 10, Mobile Top 10, Top 10 for LLM Apps, CWE Top 25 | strong |

Each role is defined once, in `skills/agent-engineering-roles/references/role-*.md`. Which roles run for
which kind of task is in `SKILL.md`.

## Where it runs

| Where | How agents start | Where you see them |
|---|---|---|
| [Herdr](https://herdr.dev) | a terminal per agent, in its own tab, through `scripts/herdr-crew.py` | the Crew Board and Task Plan panels (the `agent-crew-board` layout in [assadf/dotfiles](https://github.com/assadf/dotfiles)); each task gets its own space |
| Claude Code | subagents (Agent tool) | the session |
| OpenCode | subagents (task tool) | the session |
| Pi | one-shot `pi --print` processes (Pi has no built-in subagents) | reports in the run folder |
| anything else | the Lead plays each role in turn | reports in the run folder |

Details per tool: `skills/agent-engineering-roles/references/harnesses.md`.

## Install

```sh
git clone https://github.com/assadf/agent-engineering-roles ~/.local/share/agent-engineering-roles
~/.local/share/agent-engineering-roles/install.sh
```

This symlinks the skill into `~/.claude/skills/` (Claude Code; OpenCode reads it too) and
`~/.agents/skills/` (Pi, OpenCode). Other folders: `AER_SKILL_DIRS="<dir> <dir>" ./install.sh`.
Remove with `./install.sh --uninstall`. The dotfiles repo does the clone and the links for you.

## Use

In your repo, start your agent and invoke the skill, e.g. in Claude Code:

```
/agent-engineering-roles owner/repo#123
/agent-engineering-roles ABC-123
/agent-engineering-roles add rate limiting to the login endpoint
```

(In Pi: `/skill:agent-engineering-roles ...`; in OpenCode, ask for it by name.)

- GitHub issues need the GitHub MCP server or `gh`; Jira tickets need a Jira/Atlassian MCP server.
- Work goes on branch `task/<slug>`; plan, context and reports go in `<repo>/.crew/<slug>/`, which is
  added to `.git/info/exclude` and never committed.
- Nothing is pushed, merged or posted without you choosing it at the end.

## Layout

```
skills/agent-engineering-roles/
  SKILL.md                    the Lead: modes, understanding, plan, crew choice, coordination
  references/role-*.md        one file per role
  references/harnesses.md     how to start and run agents in Herdr, Claude Code, OpenCode, Pi, solo
  assets/plan-template.md     the plan the Lead fills in
  scripts/herdr-crew.py       Herdr: roster, spawn, state, handoff (worktree + space), context
install.sh
```
