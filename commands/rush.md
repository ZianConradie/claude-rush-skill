---
description: Timed task. Usage: /rush <time> <task>  (time: 50s, 10m, 3h, 1h30m) or /rush stop
argument-hint: <time> <task> | stop
allowed-tools: Bash(python3:*)
---
!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/rush.py" start $ARGUMENTS`

Task to do within the time limit: $ARGUMENTS

Work on the task. If you finish before the time limit, stop; no need to keep going. If the time limit passes first, you will be asked for a report.
