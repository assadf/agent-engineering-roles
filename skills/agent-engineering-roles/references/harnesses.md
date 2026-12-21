# Starting and running the crew, per mode

Read the section for the mode you picked in step 1 of SKILL.md. `<skill>` is the skill's folder,
`<run>` the run folder, `<wt>` the task's worktree.

## Model tiers

| Tier | Claude Code | OpenCode, Pi, others |
|---|---|---|
| top | `fable` | the most capable model configured; ask the user once if unsure |
| strong | `opus` | a strong coding model |
| standard | `sonnet` | a fast, cheaper model |

If a tier's model isn't available, use the next one up and say so in the plan.

## Herdr

The helper script is `python3 <skill>/scripts/herdr-crew.py` (below: `crew`). Its labels drive the Crew
Board (Not started / Working / Done) and the Task Plan panel.

**Workspace: one Herdr space per task.**
- Already in a worktree made for this task (e.g. a space from Herdr's New worktree): stay; you are the Lead.
- Otherwise, once the plan is approved, hand off. This makes branch `task/<slug>`, a worktree in Herdr's
  worktrees folder, a new space named after the task, and a new Lead there with your roster, plan and
  attached context:
  ```sh
  crew handoff --task <slug> --plan <run>/plan.md --base <base> -- \
    <your CLI> "Use the agent-engineering-roles skill. Lead the approved task in <run>/plan.md (context: <run>/context.md). The plan is approved: start at step 5."
  ```
  `<your CLI>` is the program you run in, with the Lead's model: `claude --model opus`, `opencode`, `pi`.
  Tell the user to switch to the new space (its board shows the crew), then mark your own part done:
  `crew state $HC_TERMINAL_ID done`. Your board keeps a card for the task.
- The new Lead (started with "start at step 5") reads the plan and context, runs
  `crew roster --task <slug> --plan <run>/plan.md <roles...>` again, and goes on with the crew.

**Start an agent** (all agents of a parallel step together):
```sh
crew spawn <role> --task <slug> --cwd <wt> --model <model> -- <command>
```
The command, by harness (the task message is the last argument):
- Claude Code: `claude --model <model> "<task message>"`; implementer: add `--permission-mode acceptEdits`
- OpenCode: `opencode --model <provider/model> --prompt "<task message>"` (check `opencode --help`)
- Pi: `pi --model <model> "<task message>"`

It prints `{"address", "name", "tab"}`; the agent is named `<slug>-<short>` (arch, impl, test, perf,
review, sec). If `tab` is false, tell the user `hc attach <name>` shows it. If the agent shows a
folder-trust prompt, `hc read <name>` then `hc keys <name> enter`.

**Reporting line for the task message:**
`Report to the Lead with: hc send <your $HC_TERMINAL_ID> "<role>: <verdict> - <summary>. Report: <path>"`

**Coordinate**
- Wait with `hc wait --children any`; on `reason: timeout`, wait again. Don't sleep or poll.
- Messages arrive tagged `<hc from="...">`. Read the report file before acting.
- Follow-up work to a live agent: `crew state <name> working`, then `hc send <name> "<message>"`.
- When you accept an agent's report and it has nothing left: `crew state <name> done`.
- An agent errored or exited: `hc read <name>`, retry once or tell the user.
- `crew ls` lists your agents and their state.

## Claude Code (native subagents)

**Workspace:** create the worktree yourself:
`git worktree add -b task/<slug> <main checkout>/.worktrees/<slug> <base>`.
Don't use the Agent tool's `isolation: "worktree"`: that gives each agent its own copy, and the crew
must share one.

**Start an agent:** the Agent tool with `subagent_type: "general-purpose"`, `model` from the tier table,
`description: "<role> for <slug>"`, and the task message as `prompt`, starting with
`Work only in <wt> (use absolute paths; cd there in each shell command).`
For a parallel step, start them in one message with `run_in_background: true`; you are told when each finishes.

**Reporting line:** `End your final message with: <role>: <verdict> - <summary>. Report: <path>`

**Coordinate:** a subagent's final message is its report summary; read the report file. To send fixes
or a re-check to the same agent, use SendMessage to it (it keeps its context); start a new one only if it
is gone.

## OpenCode (native subagents)

**Workspace:** as for Claude Code (`git worktree add ... <main checkout>/.worktrees/<slug>`).

**Start an agent:** the task tool with the `general` subagent and the task message as its prompt,
starting with the same "Work only in <wt>" line. Start a parallel step's agents together. If your
OpenCode config defines agents with models per tier, use them; otherwise models follow your config.

**Reporting line and coordination:** as for Claude Code. If you can't resume a subagent, start a new one
for the fix round and point it at the earlier reports.

## Headless CLI (e.g. Pi, which has no built-in subagents)

**Workspace:** as for Claude Code.

**Start an agent:** run a one-shot agent process in the worktree, with its output kept in the run folder:
```sh
cd <wt> && pi --model <model> --print "<task message>" > <run>/reports/<role>-<round>.log 2>&1
```
(Other CLIs: `claude -p --model <model> "<task message>"`, `opencode run "<task message>"`.)
Run a parallel step's agents in the background (`&`, then `wait`), sequential steps in order. Implementer
processes may need their CLI's auto-approve or edit-permission flag; check its `--help`.

**Reporting line:** `Write your report to <path>; your last line of output: <role>: <verdict> - <summary>`

**Coordinate:** when a process ends, read its report. One-shot agents don't keep context: for a fix
round start a new one with the findings and the earlier reports.

## Solo (no way to start agents)

Do each step yourself, in the plan's order: read the role file, work strictly within that role (e.g.
review without fixing), and write its report to `<run>/reports/<role>-<round>.md` before you go to the
next role. Tell the user up front that the crew is running as one agent.
