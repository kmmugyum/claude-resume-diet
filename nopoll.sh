#!/bin/bash
# Claude Code PreToolUse hook: block waiting/polling commands (sleep >=5, while/until loops, tail -f, watch).
# A one-shot status check passes. Start long jobs with nohup/tmux and end the turn.
c=$(jq -r '.tool_input.command // empty')
if grep -Eq 'sleep +([5-9]|[0-9]{2,})|(while|until) .*(sleep|do)|tail +-[fF]|(^|[ ;&|])watch ' <<<"$c"; then
  echo "polling blocked: start the job with nohup/tmux and end this turn with 'status: running'. The caller will check later." >&2
  exit 2
fi
exit 0
