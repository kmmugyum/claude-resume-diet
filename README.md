<p align="center">
  <img src=".github/assets/banner.svg" alt="claude-cli-token-kit: stop re-reading the same context, stop paying for polling">
</p>

<p align="center">
  <strong>Three small scripts that cut Claude Code usage in long-running <code>claude -p --resume</code> sessions.</strong>
  <br>
  No daemon, no dependencies beyond <code>bash</code>, <code>jq</code> and <code>python3</code>.
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/shell-bash-4EAA25?logo=gnubash&logoColor=white" alt="bash">
  <img src="https://img.shields.io/badge/python-3.8%2B-3776AB?logo=python&logoColor=white" alt="Python 3.8+">
  <img src="https://img.shields.io/badge/Claude%20Code-hooks-D97757" alt="Claude Code hooks">
</p>

<p align="center">
  <a href="#quickstart">Quickstart</a> &bull;
  <a href="#how-it-works">How it works</a> &bull;
  <a href="#measured">Measured</a> &bull;
  <a href="#evidence">Evidence</a> &bull;
  <a href="#limits">Limits</a>
</p>

<p align="center">
  <a href="README.md">English</a> &bull;
  <a href="README_ko.md">한국어</a>
</p>

<br>

**① Block polling.** `nopoll.sh` is a PreToolUse hook that stops `sleep ≥5`, `while`/`until` loops, `tail -f` and `watch`. Every poll is another API call that re-reads the whole context; in our sessions polling was 36% of all tool calls.

**② Compact before it hurts.** `compact_if_big.sh` runs `/compact` once on Sonnet when a resumed session's context passes a limit (80K by default). The prompt keeps open issues open and tags facts `[verified]` or `[inferred]`.

**③ Measure, don't guess.** `compare.py` reports weighted tokens and API calls per user turn before and after a change, with a bootstrap 95% CI.

## Quickstart

```bash
git clone https://github.com/kmmugyum/claude-cli-token-kit.git
cd claude-cli-token-kit
KIT=$PWD

# 1. Point the hook at this folder
sed "s#/path/to/claude-cli-token-kit#$KIT#" settings.example.json > settings.json

# 2. Run your resumed session with the hook
SID=$(claude -p "start the job" --settings "$KIT/settings.json" --output-format json | jq -r .session_id)
claude -p "check progress" --resume "$SID" --settings "$KIT/settings.json"

# 3. After each resumed call, compact if the context grew past 80K
"$KIT/compact_if_big.sh" "$SID"

# 4. Later, compare usage before and after the time you switched (UTC)
python3 "$KIT/compare.py" 2026-12-10T15:45
```

Want the hook in every session? Merge the `hooks` block of `settings.json` into `~/.claude/settings.json`.

## How it works

```mermaid
flowchart LR
  A[claude -p --resume] -->|Bash tool call| H{nopoll.sh}
  H -->|sleep / tail -f / loop| X[blocked, exit 2<br/>model ends the turn]
  H -->|one-shot check| R[runs]
  A -->|turn done| C{context > 80K?}
  C -->|yes| K[/compact on Sonnet/]
  C -->|no| N[nothing]
```

| File | What it does |
|---|---|
| `nopoll.sh` | Reads the tool input as JSON, matches waiting patterns, exits 2 with a reason the model can act on. |
| `settings.example.json` | Hook registration for `claude --settings`. |
| `compact_if_big.sh <sid> [max]` | Finds the session log, reads the last request's context size, runs `/compact` once if it is over `max`. |
| `compare.py <time> [min_turns] [glob]` | Splits logged turns at `time`, weights tokens (input 1, cache write 1.25, cache read 0.1, output 5), bootstraps the difference. |

## Measured

4 long-running resumed sessions, about 4 hours, before the change:

| Bottleneck | Measured | Fix |
|---|---|---|
| Context grows without compaction; each call re-reads it from cache | 145K–295K tokens per session; cache reads were the bulk of weighted usage | `compact_if_big.sh` |
| Waiting by polling | 198 of 556 tool calls (36%) | `nopoll.sh` |


## Evidence

| Step | Our measurement (cause) | Literature |
|---|---|---|
| nopoll | 198 of 556 tool calls (36%) were waits; every call re-reads the whole context | [LLMCompiler](https://arxiv.org/abs/2312.04511): batching calls, cost down up to 6.7x vs ReAct. [ReWOO](https://arxiv.org/abs/2305.18323): 5x token efficiency |
| compact | 145K–295K context per session, re-read from cache on every call | [The Complexity Trap](https://arxiv.org/abs/2508.21433): cost about halved at equal solve rate. [AgentDiet](https://arxiv.org/abs/2509.23586): input tokens down 39.9–59.7%. [SWE-Pruner](https://arxiv.org/abs/2601.16746): tokens down 23–54% |
| compact prompt | – | [CompAct-Bench](https://arxiv.org/abs/2611.25673): compaction is lossy. [Source-Judged Compaction](https://arxiv.org/abs/2610.20927): summaries carry unsupported conclusions. Hence `[verified]`/`[inferred]` tags |

Literature numbers come from each paper's own setup (abstracts checked), not from this kit.

## Result so far

Before vs after the switch, per user turn, `compare.py` on our logs:

| Metric | Difference | 95% CI | Verdict |
|---|---|---|---|
| Weighted tokens | −103K | [−192K, +13K] | CI includes 0: inconclusive |
| API calls | −2.2 | [−7.4, +3.6] | CI includes 0: inconclusive |

n = 101 turns before, 6 after. The three changes went in together, so their separate effects are not identified. This table will be updated when more turns accumulate.

## Limits

- `nopoll.sh` also blocks legitimate waits of 5 s or more. Start long jobs with `nohup` or `tmux` instead.
- Compaction can drop context. Read the first reply after a compaction.
- `compare.py` assigns each turn to the side of `time` on which it starts. Other changes in the same window confound the result.

## Why not rtk or context-mode?

Both are good tools. Claude Code already saves large tool outputs to a file and shows a 2 KB preview, so filtering output adds little here; the cost in long sessions comes from re-reading context and from the number of calls. ccusage measures usage but does not reduce it.

## License

MIT
