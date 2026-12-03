# Claude Wrapped

Your year with Claude Code, Spotify Wrapped style: minutes with Claude, prompts, your longest
streak, peak hours, top projects and models. You get a page to scroll through and two cards ready
to post (1080×1920 for stories, 1080×1080 for LinkedIn and X).

It runs entirely on your computer. It reads the history Claude Code already keeps in
`~/.claude/projects` and only counts things. Nothing is uploaded, and none of your prompts are
copied anywhere.

## Install

You need Claude Code, git and Python 3.9 or newer.

**Mac / Linux**
```bash
git clone https://github.com/syedzeeshan-27/claude-wrapped ~/.claude/skills/claude-wrapped
```

**Windows (PowerShell)**
```powershell
git clone https://github.com/syedzeeshan-27/claude-wrapped "$HOME\.claude\skills\claude-wrapped"
```

Then start a new Claude Code session and type:

```
/claude-wrapped
```

Claude asks whether to show your project names on the cards, runs the script, shows you the
results and offers a caption. The first time, it may offer to install Playwright, which it needs to
turn the cards into PNG images.

## Run it without Claude

```bash
python ~/.claude/skills/claude-wrapped/scripts/wrapped.py
```

Options: `--year 2025`, `--hide-projects`, `--no-png`, `--out FOLDER`, `--dir PATH-TO-PROJECTS`.

## How the numbers work

- **Minutes with Claude**: the time between your messages and Claude's replies, added up. Any gap
  longer than 15 minutes counts as a break. Two sessions running at once are counted once.
- **Prompts**: messages you typed. Tool output, app notes and interruptions don't count.
- **Streak**: the most days in a row with at least one prompt.
- Claude Code deletes old history after a while by default, so early months may be missing.
