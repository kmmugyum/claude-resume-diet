# claude-cli-token-kit

Three small scripts that cut Claude Code (`claude -p --resume`) usage in long-running scripted sessions.

Bottlenecks measured on 4 long-running resumed sessions over about 4 hours:

| Bottleneck | Measured | Fix |
|---|---|---|
| Resumed sessions grow without compaction; every API call re-reads the whole context from cache | contexts of 145–295K tokens; cache reads were the bulk of weighted usage | `compact_if_big.sh` |
| Agents wait by polling (`sleep`, `tail -f`, `while` loops) and re-read the context on every poll | 198 of 556 tool calls (36%) | `nopoll.sh` hook |

Requires `bash`, `jq` and the `claude` CLI; tested on macOS and Linux (`tac` fallback).

## Files
- `nopoll.sh`: PreToolUse hook that blocks `sleep ≥5`, `while`/`until` loops, `tail -f` and `watch` (exit 2 tells the model why). A one-shot status check still passes. Wire it in with `settings.example.json` via `claude --settings <file>`.
- `compact_if_big.sh <session-id> [max=80000]`: run it after each resumed call. When the last request's context exceeds `max`, it runs `/compact` once on sonnet. The prompt keeps unresolved issues unresolved and tags facts `[verified]` or `[inferred]`, because summaries tend to turn open issues into conclusions (CompAct-Bench, arXiv 2611.25673) and to mix the summarizer's guesses into facts (arXiv 2610.20927).
- `compare.py <change_time_utc> [min_turns] [projects_glob]`: before/after weighted tokens and API calls per user turn, with a bootstrap CI95. Use it to check whether a change actually helped.

## Known limits
- `nopoll.sh` also blocks legitimate waits of 5 seconds or more; start long jobs with `nohup`/`tmux` instead.
- Compaction can lose context. Check the first reply after a compaction.
- `compare.py` attributes a turn's tokens to the side of `change_time` on which the turn starts. Other changes in the same window confound the comparison.

## Not included, and why
- rtk / context-mode: Claude Code already stores large tool outputs in a file and shows a 2KB preview, so output filtering gains little.
- ccusage: measures usage but does not reduce it.
