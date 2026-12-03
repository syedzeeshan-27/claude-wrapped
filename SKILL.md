---
name: claude-wrapped
description: Make a Spotify-Wrapped-style year in review of the user's Claude Code usage (minutes with Claude, prompts, streaks, peak hours, top projects and models) as a web page plus two shareable PNG cards, and a short caption to post them with. Use when the user types /claude-wrapped or asks for their Claude wrapped, Claude Code year in review, or a shareable card of their Claude usage.
---

# Claude Wrapped

Everything runs on the user's computer. The script reads the Claude Code transcripts in
`~/.claude/projects` and keeps only counts, never what anyone typed. Never upload the stats,
the transcripts or the cards anywhere, and never quote prompt text back to the user.

## Steps

1. **Ask one question first:** "The cards are made for sharing. Show your project folder names on
   them, or hide them?" Hidden is the safer default if the user doesn't care.

2. **Run the script** that sits next to this file, at `scripts/wrapped.py`. Use `python`, or
   `python3` / `py` if that's what the machine has. Add `--hide-projects` if they chose to hide names.
   ```
   python "<this skill's folder>/scripts/wrapped.py" --out claude-wrapped-<year>
   ```
   It can take a minute or two on a big history, so give the command a long timeout.
   Options: `--year 2025` for another year, `--no-png` to skip the images, `--dir PATH` if their
   history lives somewhere else.

3. **If it says Playwright isn't installed**, the page still works but there are no PNG cards.
   Offer to install it, and say it downloads a browser of about 150 MB. Only run this after a yes:
   `pip install playwright` then `python -m playwright install chromium`. Then run step 2 again.

4. **Show the results.** Open `wrapped.html` for them, and show `card-story.png` (1080x1920, for
   stories) and `card-square.png` (1080x1080, for LinkedIn, X and feed posts). Look at both PNGs
   yourself first: if text is cut off or overlaps, say so plainly.

5. **Offer a caption.** Read `stats.json` and write a short post (5 to 7 lines) in the style of
   Spotify Wrapped. Use only real numbers from `stats.json`. One clearly-a-joke line is fine.
   End with the streak challenge and a pointer to the link. Template, adapt freely:
   ```
   My Claude Code Wrapped just dropped 🎧
   {minutes} minutes with Claude this year. That's {hours_spent} hours.
   Top artist: {models[0][0]} ({models[0][2]}% of my replies)
   Peak listening hours: {two busiest hours}. No further questions.
   Longest streak: {streak} days in a row.
   Did you beat my {streak}-day streak? Link to make yours in the first comment 👇
   ```
   The link to share is wherever this skill was installed from (its GitHub page).

## Good to know when answering questions

- "Minutes with Claude" is an estimate: the time between the user's messages and Claude's replies,
  with any gap over 15 minutes counted as a break. Parallel sessions are counted once.
- A prompt is a message the user typed. Tool results, app notes and interruptions don't count.
- Claude Code deletes old transcripts after a while by default (the `cleanupPeriodDays` setting),
  so early months may be missing. The page says what date range it covers.
- Times use the computer's own time zone.
