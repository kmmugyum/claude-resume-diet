#!/usr/bin/env python3
"""Before/after comparison of Claude Code usage per user turn: weighted tokens and API calls, bootstrap CI95.
usage: compare.py <change_time_utc e.g. 2026-12-10T15:45> [min_turns=20] [projects_glob=~/.claude/projects/*]
Weights approximate API pricing: input 1, cache write 1.25, cache read 0.1, output 5."""
import glob, json, os, random, statistics as st, sys

T0 = sys.argv[1]
MIN = int(sys.argv[2]) if len(sys.argv) > 2 else 20
D = os.path.expanduser(sys.argv[3] if len(sys.argv) > 3 else "~/.claude/projects/*")
turns = {"pre": [], "post": []}  # per turn: [weighted tokens, API calls]
for f in glob.glob(D + "/*.jsonl"):
    cur, seen = None, set()
    for l in open(f, errors="ignore"):
        try: e = json.loads(l)
        except ValueError: continue
        ts, m = e.get("timestamp", ""), e.get("message") or {}
        if e.get("type") == "user" and isinstance(m.get("content"), str):  # real prompt, not a tool result
            cur = [0.0, 0]; turns["post" if ts >= T0 else "pre"].append(cur)
        u = m.get("usage")
        if cur and u and m.get("id") not in seen:  # one API response spans several log lines
            seen.add(m.get("id"))
            cur[0] += u.get("input_tokens", 0) + 1.25 * u.get("cache_creation_input_tokens", 0) + .1 * u.get("cache_read_input_tokens", 0) + 5 * u.get("output_tokens", 0)
            cur[1] += 1
pre, post = turns["pre"], turns["post"]
if len(pre) < MIN or len(post) < MIN:
    sys.exit(f"not enough turns: pre {len(pre)}, post {len(post)} (need {MIN} each)")

def ci(k):
    mean = lambda xs: st.mean(x[k] for x in xs)
    d = sorted(mean(random.choices(post, k=len(post))) - mean(random.choices(pre, k=len(pre))) for _ in range(2000))
    return mean(post) - mean(pre), d[50], d[1949]

w, c = ci(0), ci(1)
print(f"weighted tokens/turn Δ{w[0]/1e3:+.0f}K CI95[{w[1]/1e3:+.0f},{w[2]/1e3:+.0f}] · "
      f"calls/turn Δ{c[0]:+.1f} CI95[{c[1]:+.1f},{c[2]:+.1f}] (n {len(pre)}→{len(post)})")
