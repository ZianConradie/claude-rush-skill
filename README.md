# rush

Timed tasks for Claude Code. Each chat gets its own clock. Give the model a deadline. If it finishes early, it stops. If the deadline passes while it is still working, it must write a report of what is done and what is left.

    /rush:rush 10m fix the login bug
    /rush:rush stop

- Each user message and each tool call: the model is told how much time is left.
- Finishes before the deadline: the timer clears and the model may stop.
- Deadline passes while still working: each tool call says time is up. Ignored 3 times after the deadline, the model is force-stopped.
- The model stops after the deadline: it is asked for a report once.

## Install

From a local clone:

    claude plugin marketplace add /path/to/rush
    claude plugin install rush@rush-local

Time formats: `50s`, `10m`, `3h`, `1h30m`, `1h30m20s`.

Timer state is per chat, in `~/.claude/rush/<session_id>.json`. Timers from abandoned chats are removed after their deadline plus one day, on the next `/rush:rush` start.

## License

GPL-3.0-only. See [LICENSE](LICENSE).
