#!/usr/bin/env python3
"""herdr-crew: the Herdr side of the team skill (agent-engineering-roles).

Run it from the Lead's terminal (HC_TERMINAL_ID must be set). It only uses hc and herdr-app, and puts
labels on terminals that Herdr's Crew Board and Task Plan panels read:

  Lead:   crew.lead=1  crew.task=<slug>  crew.roster=<role,role,...>  crew.plan=<plan path>
          crew.branch, crew.worktree (after handoff)  crew.state=done (when the task is finished)
          crew.context=<JSON list of files/URLs> (set by the Task Plan panel when you attach context)
  Agent:  crew.role=<role>  crew.task=<slug>  crew.model=<model>  crew.state=done|working

Commands
  context                       files and URLs attached in the Task Plan panel, one per line
  roster --task S --plan P R..  set this Lead's task, plan and crew (the board's Not started cards)
  spawn ROLE --task S --cwd D [--model M] -- ARGV...
                                start ROLE as ARGV (e.g. claude --model opus "<task message>") in its
                                own tab; prints {"address", "name"}
  state TERMINAL done|working|clear
                                mark an agent's (or the Lead's) card; TERMINAL is t7, a name, or $HC_TERMINAL_ID
  handoff --task S --plan P [--base B] [--branch BR] -- ARGV...
                                new git worktree + its own Herdr space + a new Lead there running ARGV;
                                prints {"address", "space", "worktree", "branch", "base"}
  ls                            this Lead's agents: name, role, state
"""
import argparse
import json
import os
import re
import secrets
import shlex
import shutil
import subprocess
import sys
import time

HOME = os.path.expanduser("~")
ROLES = ["architect", "implementer", "tester", "performance-tester", "code-reviewer", "security-reviewer"]
SHORT = {"architect": "arch", "implementer": "impl", "tester": "test", "performance-tester": "perf",
         "code-reviewer": "review", "security-reviewer": "sec"}


def die(msg, code=1):
    print(f"herdr-crew: {msg}", file=sys.stderr)
    sys.exit(code)


def tool(name, *fallbacks):
    for c in (shutil.which(name), *fallbacks):
        if c and os.path.exists(c):
            return c
    return None


HC = tool("hc", f"{HOME}/.local/bin/hc")
HERDR = tool("herdr-app", f"{HOME}/.local/share/herdr-app/herdr-app", "/Applications/Herdr.app/Contents/MacOS/herdr-app")


def sh(argv, check=True):
    r = subprocess.run(argv, capture_output=True, text=True)
    if check and r.returncode != 0:
        die(f"{' '.join(shlex.quote(a) for a in argv)}\n{(r.stderr or r.stdout).strip()}")
    return r


def hc(*args, check=True):
    if not HC:
        die("hc not found: is Herdr installed?")
    return sh([HC, *args], check=check)


def hc_json(*args):
    return json.loads(hc(*args, "--json").stdout or "{}")


def herdr(cmd, args):
    if not HERDR:
        return False
    return sh([HERDR, "do", cmd, json.dumps(args)], check=False).returncode == 0


def shown_tab():
    if not HERDR:
        return None
    try:
        return json.loads(sh([HERDR, "status"], check=False).stdout or "{}").get("tab")
    except ValueError:
        return None


def me():
    addr = os.environ.get("HC_TERMINAL_ID")
    if not addr:
        die("run it from the Lead's terminal inside Herdr (HC_TERMINAL_ID is not set)")
    return addr


def labels(addr):
    return hc_json("get", addr).get("labels") or {}


def check_slug(slug):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,23}", slug):
        die("task slug: 1-24 of a-z 0-9 -, starting with a letter or digit")


def cmd_context(_a):
    raw = labels(me()).get("crew.context")
    try:
        items = json.loads(raw) if raw else []
    except ValueError:
        items = [raw]
    for x in items:
        print(x)


def cmd_roster(a):
    check_slug(a.task)
    bad = [r for r in a.roles if r not in ROLES]
    if bad:
        die(f"unknown role(s): {', '.join(bad)} (roles: {', '.join(ROLES)})")
    kv = ["crew.lead=1", f"crew.task={a.task}", f"crew.roster={','.join(a.roles)}"]
    if a.plan:
        kv.append(f"crew.plan={os.path.abspath(a.plan)}")
    hc("label", me(), *kv)
    print(f"roster for {a.task}: {', '.join(a.roles) or '(none)'}")


def cmd_spawn(a):
    me()
    check_slug(a.task)
    if a.role not in ROLES:
        die(f"unknown role {a.role} (roles: {', '.join(ROLES)})")
    argv = a.argv
    if not argv:
        die("give the command after --, e.g. -- claude --model opus \"<task message>\"")
    name = a.name or f"{a.task[:20]}-{SHORT[a.role]}"
    run = ["run", "--bg", "--json", "--name", name, "--cwd", os.path.abspath(a.cwd),
           "--label", f"crew.role={a.role}", "--label", f"crew.task={a.task}"]
    if a.model:
        run += ["--label", f"crew.model={a.model}"]
    out = hc_json(*run, "--", *argv)
    address = out.get("address") or out.get("id")
    # Give it a tab in this space (it stays headless if that fails: hc attach shows it), then go back
    # to the tab you were on, so the Lead's chat stays in view.
    shown = shown_tab()
    tab = False
    for _ in range(20):
        if herdr("terminal.keep", {"terminal": address, "place": "tab"}):
            tab = True
            break
        time.sleep(0.25)
    if tab and shown:
        herdr("tab.select", {"id": shown})
    print(json.dumps({"address": address, "name": name, "tab": tab,
                      "first_message": out.get("first_message")}))


def cmd_state(a):
    value = "" if a.value == "clear" else a.value
    hc("label", a.terminal, f"crew.state={value}")
    print(f"{a.terminal}: {a.value}")


def worktrees_dir():
    try:
        with open(f"{HOME}/.config/herdr-app/settings.json") as f:
            d = json.load(f).get("worktrees", {}).get("directory")
        if d:
            return os.path.expanduser(d)
    except (OSError, ValueError):
        pass
    return f"{HOME}/.herdr/worktrees"


def cmd_handoff(a):
    lead = me()
    check_slug(a.task)
    argv = a.argv
    if not argv:
        die("give the new Lead's command after --")
    top = sh(["git", "rev-parse", "--show-toplevel"], check=False).stdout.strip()
    if not top:
        die("not in a git repository")
    common = sh(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"]).stdout.strip()
    main = os.path.dirname(common) if os.path.basename(common) == ".git" else top
    branch = a.branch or f"task/{a.task}"
    base = a.base or sh(["git", "-C", top, "rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
    folder = os.path.join(worktrees_dir(), os.path.basename(main), branch.replace("/", "-"))
    if os.path.exists(folder):
        die(f"{folder} already exists: reuse it (start the Lead there yourself) or pick another slug")
    os.makedirs(os.path.dirname(folder), exist_ok=True)
    exists = sh(["git", "-C", main, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"], check=False).returncode == 0
    sh(["git", "-C", main, "worktree", "add", *([folder, branch] if exists else ["-b", branch, folder, base])])

    mine = labels(lead)
    space, tab = "sp" + secrets.token_hex(16), "tb" + secrets.token_hex(16)
    kv = {"crew.lead": "1", "crew.task": a.task, "crew.branch": branch, "crew.worktree": folder,
          "herdr.space": space, "herdr.tab": tab}
    if a.plan:
        kv["crew.plan"] = os.path.abspath(a.plan)
    for k in ("crew.roster", "crew.context"):
        if mine.get(k):
            kv[k] = mine[k]
    run = ["run", "--bg", "--json", "--keep", "--outlive-parent", "--name", f"lead-{a.task}"[:32], "--cwd", folder]
    for k, v in kv.items():
        run += ["--label", f"{k}={v}"]
    new = hc_json(*run, "--", *argv).get("address")
    # Herdr makes the space when it sees the labels; name it after the task.
    for _ in range(40):
        if herdr("space.rename", {"id": space, "name": a.task}):
            break
        time.sleep(0.25)
    print(json.dumps({"address": new, "space": space, "worktree": folder, "branch": branch, "base": base}))


def cmd_ls(_a):
    lead = me()
    rows = []
    for t in hc_json("ls", "--all").get("terminals", []):
        if t.get("parent") != lead:
            continue
        full = hc_json("get", t["address"])
        l = full.get("labels") or {}
        state = "exited" if full.get("state") != "live" else l.get("crew.state") or (full.get("status") or {}).get("state") or "idle"
        rows.append((full.get("name") or t["address"], l.get("crew.role", "?"), state, t["address"]))
    if not rows:
        print("no agents yet")
    for r in rows:
        print(f"{r[0]:<28} {r[1]:<20} {r[2]:<9} {r[3]}")


def main():
    p = argparse.ArgumentParser(prog="herdr-crew", description=__doc__.split("\n")[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("context").set_defaults(fn=cmd_context)
    s = sub.add_parser("roster")
    s.add_argument("--task", required=True)
    s.add_argument("--plan")
    s.add_argument("roles", nargs="*")
    s.set_defaults(fn=cmd_roster)
    s = sub.add_parser("spawn")
    s.add_argument("role")
    s.add_argument("--task", required=True)
    s.add_argument("--cwd", required=True)
    s.add_argument("--model")
    s.add_argument("--name")
    s.set_defaults(fn=cmd_spawn)
    s = sub.add_parser("state")
    s.add_argument("terminal")
    s.add_argument("value", choices=["done", "working", "clear"])
    s.set_defaults(fn=cmd_state)
    s = sub.add_parser("handoff")
    s.add_argument("--task", required=True)
    s.add_argument("--plan")
    s.add_argument("--base")
    s.add_argument("--branch")
    s.set_defaults(fn=cmd_handoff)
    sub.add_parser("ls").set_defaults(fn=cmd_ls)
    # Everything after the first "--" is the command to run (spawn, handoff).
    args = sys.argv[1:]
    cmd = []
    if "--" in args:
        i = args.index("--")
        args, cmd = args[:i], args[i + 1:]
    a = p.parse_args(args)
    a.argv = cmd
    a.fn(a)


if __name__ == "__main__":
    main()
