#!/usr/bin/env python3
"""Claude Wrapped: a year-in-review of your Claude Code usage.

Reads the session transcripts Claude Code keeps on this computer
(~/.claude/projects/**/*.jsonl), counts things, and writes:
  stats.json          every number, so Claude can write a caption from it
  wrapped.html        the full page, open it in a browser
  card-story.png      1080x1920, for stories
  card-square.png     1080x1080, for LinkedIn / X / feed posts
Nothing is uploaded anywhere. Only counts are kept, never what you typed.

Usage:  python wrapped.py [--year 2026] [--out DIR] [--hide-projects] [--no-png] [--dir PATH]
"""
import argparse, collections, datetime as dt, json, os, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATES = HERE.parent / "templates"
IDLE_CAP_MIN = 15  # gaps longer than this between events count as a break, not time spent

TOOL_NAMES = {
    "Read": "Read files", "Bash": "Run commands", "Edit": "Edit files", "Write": "Write files",
    "PowerShell": "PowerShell", "Grep": "Search code", "Glob": "Find files", "WebFetch": "Read web pages",
    "WebSearch": "Web search", "Agent": "Helper agents", "Task": "Helper agents", "TodoWrite": "To-do lists",
    "MultiEdit": "Edit files", "NotebookEdit": "Edit notebooks",
}


def open_long(path: Path):
    p = str(path.resolve())
    if os.name == "nt" and not p.startswith("\\\\?\\"):
        p = "\\\\?\\" + p  # Windows: transcript paths often pass the 260-char limit
    return open(p, encoding="utf-8", errors="replace")


def project_from_cwd(cwd):
    if not cwd:
        return None
    if "scratch-workspaces" in cwd or "scratch_workspaces" in cwd:
        return "(no folder)"
    parts = [x for x in re.split(r"[\\/]+", cwd) if x]
    if ".claude" in parts:  # worktrees live under <project>/.claude/worktrees/<name>
        i = parts.index(".claude")
        parts = parts[:i] or parts
    return parts[-1] if parts else cwd


def pretty_model(m):
    m = re.sub(r"-\d{8}$", "", m.replace("claude-", ""))
    toks = m.split("-")
    fam = next((t for t in toks if t.isalpha()), None)
    nums = [t for t in toks if t.isdigit()]
    if not fam:
        return m
    return (fam.capitalize() + " " + ".".join(nums)).strip()


def pretty_tool(name):
    if name.startswith("mcp__"):
        server = name.split("__")[1] if name.count("__") >= 2 else name
        if "Browser" in server:
            return "Browser"
        if re.fullmatch(r"[0-9a-f-]{20,}", server):
            return "Connectors"
        return server.replace("_", " ").replace("-", " ")
    return TOOL_NAMES.get(name, name)


def prompt_text(msg):
    c = msg.get("content")
    if isinstance(c, list):
        if any(isinstance(x, dict) and x.get("type") == "tool_result" for x in c):
            return None
        c = " ".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text")
    if not isinstance(c, str):
        return None
    t = re.sub(r"<system-reminder>.*?</system-reminder>", "", c, flags=re.S).strip()
    if not t or t.startswith(("Caveat:", "[Request interrupted")):
        return None
    if t.startswith("<") and not t.startswith(("<command-name>", "<command-message>")):
        return None
    return t


def collect(root: Path, year: int):
    sessions = {}
    seen = set()
    models, tools = collections.Counter(), collections.Counter()
    hours, weekdays, months, days = (collections.Counter() for _ in range(4))
    proj_prompts, proj_sessions = collections.Counter(), collections.defaultdict(set)
    tok = collections.Counter()
    event_times = []
    prompts = subagents = skipped = 0

    files = list(root.rglob("*.jsonl"))
    for n, f in enumerate(files, 1):
        if n % 100 == 0:
            print(f"  read {n}/{len(files)} files...", file=sys.stderr)
        is_sub = "subagents" in f.parts
        subagents += is_sub
        try:
            fh = open_long(f)
        except OSError as e:
            skipped += 1
            print(f"  skipped {f.name}: {e}", file=sys.stderr)
            continue
        with fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                ts = d.get("timestamp")
                typ = d.get("type")
                if not ts or typ not in ("user", "assistant"):
                    continue
                try:
                    t = dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone().replace(tzinfo=None)
                except ValueError:
                    continue
                if t.year != year:
                    continue
                sid = d.get("sessionId")
                if not is_sub and sid:
                    s = sessions.setdefault(sid, {"start": t, "end": t, "proj": project_from_cwd(d.get("cwd")), "prompts": 0})
                    s["start"], s["end"] = min(s["start"], t), max(s["end"], t)
                    if not s["proj"]:
                        s["proj"] = project_from_cwd(d.get("cwd"))
                    event_times.append(t)
                if typ == "assistant":
                    m = d.get("message") or {}
                    mid = m.get("id") or d.get("uuid")
                    if mid in seen:
                        continue
                    seen.add(mid)
                    if m.get("model") and m["model"] != "<synthetic>":
                        models[pretty_model(m["model"])] += 1
                    u = m.get("usage") or {}
                    for k in ("output_tokens", "cache_read_input_tokens", "input_tokens", "cache_creation_input_tokens"):
                        tok[k] += u.get(k) or 0
                    for c in m.get("content") or []:
                        if isinstance(c, dict) and c.get("type") == "tool_use":
                            if c.get("name", "").startswith("mcp__ccd_"):
                                continue  # the desktop app's own plumbing (task list, panes), not work
                            tools[pretty_tool(c.get("name", "?"))] += 1
                elif not is_sub and not d.get("isMeta") and not d.get("isSidechain"):
                    if prompt_text(d.get("message") or {}) is None:
                        continue
                    prompts += 1
                    hours[t.hour] += 1
                    weekdays[t.strftime("%A")] += 1
                    months[t.month] += 1
                    days[t.date()] += 1
                    if sid in sessions:
                        sessions[sid]["prompts"] += 1
                        proj = sessions[sid]["proj"] or "(unknown)"
                        proj_prompts[proj] += 1
                        proj_sessions[proj].add(sid)

    # Time spent: merge every session's events on one timeline (parallel sessions are not
    # double-counted) and add up the gaps, treating any gap over IDLE_CAP_MIN as a break.
    event_times.sort()
    cap = dt.timedelta(minutes=IDLE_CAP_MIN)
    active = dt.timedelta()
    day_minutes = collections.Counter()
    for a, b in zip(event_times, event_times[1:]):
        g = b - a
        if g <= cap:
            active += g
            day_minutes[a.date()] += g.total_seconds() / 60

    return dict(sessions=sessions, models=models, tools=tools, hours=hours, weekdays=weekdays, months=months,
                days=days, proj_prompts=proj_prompts, proj_sessions=proj_sessions, tok=tok, prompts=prompts,
                subagents=subagents, skipped=skipped, files=len(files), active=active, day_minutes=day_minutes)


def summarize(c, year, hide_projects):
    days = c["days"]
    if not days:
        return None
    ds = sorted(days)
    best = cur = 0
    best_end = prev = None
    for d in ds:
        cur = cur + 1 if prev and (d - prev).days == 1 else 1
        if cur > best:
            best, best_end = cur, d
        prev = d
    streak_start = best_end - dt.timedelta(days=best - 1)
    busiest = max(days.items(), key=lambda kv: (kv[1], kv[0]))
    mnames = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    months = [[mnames[i - 1], c["months"].get(i, 0)] for i in range(ds[0].month, ds[-1].month + 1)]
    top_month = max(months, key=lambda x: x[1])
    projects = sorted(c["proj_prompts"].items(), key=lambda kv: -kv[1])[:10]
    projects = [[p, n, len(c["proj_sessions"][p])] for p, n in projects]
    if hide_projects:
        projects = [[f"Project {i + 1}", n, s] for i, (_, n, s) in enumerate(projects)]
    big = max(c["sessions"].values(), key=lambda s: s["prompts"])
    total_replies = sum(c["models"].values()) or 1
    minutes = round(c["active"].total_seconds() / 60)
    top_min_day = max(c["day_minutes"].items(), key=lambda kv: kv[1]) if c["day_minutes"] else (ds[0], 0)
    night = sum(c["hours"].get(h, 0) for h in (22, 23, 0, 1, 2))
    return {
        "year": year,
        "first_day": str(ds[0]), "last_day": str(ds[-1]),
        "prompts": c["prompts"],
        "sessions": len(c["sessions"]),
        "projects_count": len(c["proj_prompts"]),
        "active_days": len(days),
        "minutes": minutes,
        "hours_spent": round(minutes / 60),
        "minutes_per_active_day": round(minutes / len(days)),
        "top_minutes_day": [str(top_min_day[0]), round(top_min_day[1])],
        "streak": best, "streak_start": str(streak_start), "streak_end": str(best_end),
        "busiest_day": [str(busiest[0]), busiest[1]],
        "months": months, "top_month": top_month,
        "top_month_beats_rest": top_month[1] > sum(n for _, n in months) - top_month[1],
        "hours": [c["hours"].get(h, 0) for h in range(24)],
        "night_share": round(100 * night / max(c["prompts"], 1)),
        "weekdays": c["weekdays"].most_common(),
        "projects": projects,
        "projects_hidden": hide_projects,
        "biggest_session": {"proj": "a project" if hide_projects else big["proj"], "prompts": big["prompts"], "date": str(big["start"].date())},
        "models": [[m, n, round(100 * n / total_replies)] for m, n in c["models"].most_common(6)],
        "tool_calls": sum(c["tools"].values()),
        "tools": c["tools"].most_common(6),
        "output_tokens": c["tok"]["output_tokens"],
        "cache_read_tokens": c["tok"]["cache_read_input_tokens"],
        "helper_agents": c["subagents"],
        "day_counts": {str(d): n for d, n in sorted(days.items())},
        "idle_cap_minutes": IDLE_CAP_MIN,
        "files_read": c["files"], "files_skipped": c["skipped"],
    }


def render(stats, out: Path, png: bool):
    blob = json.dumps(stats, separators=(",", ":")).replace("</", "<\\/")
    written = []
    for tpl, name in (("page.html", "wrapped.html"), ("story.html", "card-story.html"), ("square.html", "card-square.html")):
        html = (TEMPLATES / tpl).read_text(encoding="utf-8").replace("__DATA__", blob)
        (out / name).write_text(html, encoding="utf-8")
        written.append(out / name)
    if not png:
        return written, None
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return written, "Playwright isn't installed, so no PNGs. Run: pip install playwright && python -m playwright install chromium"
    try:
        with sync_playwright() as p:
            browser = None
            for kw in ({}, {"channel": "chrome"}, {"channel": "msedge"}):
                try:
                    browser = p.chromium.launch(**kw)
                    break
                except Exception:
                    continue
            if not browser:
                return written, "No browser for Playwright. Run: python -m playwright install chromium"
            for name, w, h in (("card-story", 1080, 1920), ("card-square", 1080, 1080)):
                page = browser.new_page(viewport={"width": w, "height": h})
                page.goto((out / f"{name}.html").resolve().as_uri(), wait_until="networkidle", timeout=30000)
                page.evaluate("document.fonts.ready")
                page.wait_for_function("window.__cardReady === true", timeout=10000)
                over = page.evaluate("document.querySelector('.card').scrollHeight")
                page.screenshot(path=str(out / f"{name}.png"))
                if over > h:
                    print(f"  warning: {name} content is {over}px tall, taller than {h}px", file=sys.stderr)
                written.append(out / f"{name}.png")
            browser.close()
    except Exception as e:
        return written, f"PNG step failed ({e}). The HTML cards still work: open them and screenshot."
    return written, None


def main():
    ap = argparse.ArgumentParser(description="Claude Code year in review")
    ap.add_argument("--year", type=int, default=dt.date.today().year)
    ap.add_argument("--out", default=None, help="output folder (default: ./claude-wrapped-<year>)")
    ap.add_argument("--dir", default=None, help="Claude projects folder (default: ~/.claude/projects)")
    ap.add_argument("--hide-projects", action="store_true", help="replace project names with Project 1, 2, ...")
    ap.add_argument("--no-png", action="store_true", help="skip the PNG cards")
    a = ap.parse_args()

    base = Path(os.environ["CLAUDE_CONFIG_DIR"]) if os.environ.get("CLAUDE_CONFIG_DIR") else Path.home() / ".claude"
    root = Path(a.dir) if a.dir else base / "projects"
    if not root.is_dir():
        print(f"No Claude Code history found at {root}. Use --dir to point at it.")
        return 1
    print(f"Reading {root} ...", file=sys.stderr)
    stats = summarize(collect(root, a.year), a.year, a.hide_projects)
    if not stats:
        print(f"No Claude Code prompts found for {a.year} in {root}.")
        return 1
    out = Path(a.out or f"claude-wrapped-{a.year}")
    out.mkdir(parents=True, exist_ok=True)
    (out / "stats.json").write_text(json.dumps(stats, indent=1), encoding="utf-8")
    written, note = render(stats, out, not a.no_png)
    s = stats
    print(f"\nClaude Wrapped {a.year}  ({s['first_day']} to {s['last_day']})")
    pl = lambda n, w: f"{n:,} {w}{'' if n == 1 else 's'}"
    about = " (about " + pl(s["hours_spent"], "hour") + ")" if s["minutes"] >= 90 else ""
    print(f"  {pl(s['minutes'], 'minute')} with Claude{about}, {pl(s['prompts'], 'prompt')}, {pl(s['sessions'], 'session')}")
    print(f"  longest streak {pl(s['streak'], 'day')} ({s['streak_start']} to {s['streak_end']}), busiest day {s['busiest_day'][0]} ({pl(s['busiest_day'][1], 'prompt')})")
    if s["files_skipped"]:
        print(f"  note: {s['files_skipped']} transcript files could not be read")
    print("\nFiles:")
    for p in [out / "stats.json", *written]:
        print(f"  {p.resolve()}")
    if note:
        print(f"\n{note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
