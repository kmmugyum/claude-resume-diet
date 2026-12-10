#!/bin/bash
# usage: compact_if_big.sh <session-id> [max_tokens=80000]
# Run after a `claude -p --resume <sid>` call. If the last request's context exceeds the limit,
# compact the session once with a prompt that keeps open issues open and separates facts from inferences.
S=$1; MAX=${2:-80000}
J=$(ls ~/.claude/projects/*/"$S".jsonl 2>/dev/null | head -1); [ -n "$J" ] || { echo "no log for $S" >&2; exit 1; }
ctx=$(tail -r "$J" 2>/dev/null || tac "$J"); ctx=$(jq -r 'select(.message.usage.cache_read_input_tokens != null) | .message.usage | .input_tokens + .cache_read_input_tokens + .cache_creation_input_tokens' <<<"$ctx" 2>/dev/null | head -1)
[ "${ctx:-0}" -gt "$MAX" ] || exit 0
claude -p --model sonnet --resume "$S" "/compact Keep only what the next instruction needs: in-progress work, file paths, numbers, open issues. Keep unresolved issues marked unresolved. Tag each fact [verified] (seen in command output) or [inferred]." --output-format json >/dev/null && echo "compacted $S at $ctx tokens"
