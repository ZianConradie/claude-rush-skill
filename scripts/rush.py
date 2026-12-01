#!/usr/bin/env python3
"""Rush: timed task for Claude Code. One timer per chat session.

  rush.py start <time> <task...>   start a timer for this chat (called by /rush)
  rush.py start stop               cancel this chat's timer
  rush.py remind <event>           hook: add time left to context (UserPromptSubmit / PostToolUse)
  rush.py hook                     Stop hook: report once if deadline passed

State: ~/.claude/rush/<session_id>.json
"""
import json
import os
import re
import sys
import time

STATE_DIR = os.path.expanduser("~/.claude/rush")
DUR = re.compile(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?")


def parse_time(text):
    m = DUR.fullmatch(text.strip())
    if not m or not any(m.groups()):
        raise ValueError(f"bad time '{text}'. Use e.g. 50s, 10m, 3h, 1h30m")
    h, mi, s = (int(x or 0) for x in m.groups())
    total = h * 3600 + mi * 60 + s
    if total <= 0:
        raise ValueError("time must be more than 0")
    return total


def fmt(sec):
    sec = max(0, int(sec))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return " ".join(p for p in (f"{h}h" if h else "", f"{m}m" if m else "", f"{s}s" if s or not (h or m) else "") if p)


def state_path(sid):
    return os.path.join(STATE_DIR, f"{sid}.json")


def load(sid):
    try:
        with open(state_path(sid)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def save(sid, state):
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(state_path(sid), "w") as f:
        json.dump(state, f)


def clear(sid):
    try:
        os.remove(state_path(sid))
    except OSError:
        pass


def hook_session_id():
    # Hooks get session_id on stdin as JSON. Falls back to env for the /rush command.
    try:
        return json.load(sys.stdin).get("session_id") or ""
    except (ValueError, AttributeError):
        return ""


def prune(keep_for=86400):
    # Remove timers from abandoned chats: deadline passed more than a day ago.
    now = time.time()
    try:
        names = os.listdir(STATE_DIR)
    except OSError:
        return
    for name in names:
        path = os.path.join(STATE_DIR, name)
        try:
            with open(path) as f:
                end = json.load(f)["end"]
            if now - end > keep_for:
                os.remove(path)
        except (OSError, ValueError, KeyError):
            pass


def cmd_start(args):
    prune()
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    if not sid:
        print("Rush: no session id in environment, cannot start.")
        return
    if not args:
        print("Usage: /rush:rush <time> <task>   or   /rush:rush stop")
        return
    if args[0] == "stop":
        clear(sid)
        print("Rush stopped.")
        return
    if len(args) < 2:
        print("Usage: /rush:rush <time> <task>   e.g. /rush:rush 10m fix the login bug")
        return
    try:
        total = parse_time(args[0])
    except ValueError as e:
        print(f"Rush: {e}")
        return
    task = " ".join(args[1:])
    save(sid, {"end": time.time() + total, "total": total, "task": task, "overdue": 0})
    print(f"Rush started: {fmt(total)}. Task: {task}")


def last_assistant_text(path):
    text = ""
    try:
        with open(path) as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                msg = rec.get("message", {})
                if rec.get("type") == "assistant" or msg.get("role") == "assistant":
                    c = msg.get("content")
                    if isinstance(c, str):
                        text = c
                    elif isinstance(c, list):
                        text = " ".join(b.get("text", "") for b in c if isinstance(b, dict))
    except OSError:
        pass
    return text


def block(reason):
    print(json.dumps({"decision": "block", "reason": reason}))


def cmd_hook():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        data = {}
    sid = data.get("session_id") or ""
    state = load(sid) if sid else None
    if not state:
        return
    if "RUSH_DONE" in last_assistant_text(data.get("transcript_path", "")):
        clear(sid)
        return
    clear(sid)
    # Finished before the deadline: let it stop, no nudge.
    if state["end"] - time.time() > 0:
        return
    # Deadline passed while still going: one report request, then rush is over.
    block(
        "RUSH: TIME IS UP. Stop working now. Do not start new work. "
        "Write a report: 1) what you have done, 2) what is still left to do, "
        "3) any blockers."
    )


def cmd_remind(event):
    # Adds time left to context on each user message / tool round. Silent if no timer for this chat.
    sid = hook_session_id()
    state = load(sid) if sid else None
    if not state:
        return
    left = state["end"] - time.time()
    if left > 0:
        text = f"You have {fmt(left)} left to complete this task. Finish before this time. Task: {state['task']}"
    else:
        # Model kept calling tools after the deadline. After 3 ignored reminders, force stop.
        if event == "PostToolUse":
            state["overdue"] = state.get("overdue", 0) + 1
            if state["overdue"] >= 3:
                clear(sid)
                print(json.dumps({"continue": False,
                                  "stopReason": "RUSH: deadline passed and ignored 3 times. Force stopped."}))
                return
            save(sid, state)
        text = "RUSH: TIME IS UP. Stop working now and write the report (done, still left, blockers)."
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}))


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return
    if argv[1] == "start":
        cmd_start(argv[2:])
    elif argv[1] == "hook":
        cmd_hook()
    elif argv[1] == "remind":
        cmd_remind(argv[2] if len(argv) > 2 else "UserPromptSubmit")
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
