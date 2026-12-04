#!/bin/bash
# claude-login.sh -- "Connect your Claude plan" from the dashboard.
#
# Runs Claude Code's own sign-in (`claude auth login --claudeai`) as the
# device's user, exactly as if the owner typed it in a terminal. The sign-in
# lives in that user's ~/.claude, Claude Code's own place: Sudo never sees or
# keeps the token. The agent then hands coding jobs to Claude Code (`claude
# -p`), which runs on the owner's Claude plan instead of Sudo credit.
#
# Anthropic does not allow other apps to offer a Claude login or to run their
# own agent on a Claude plan; Claude Code itself, on the owner's own device,
# is the allowed way (Dec 2026). So Sudo's agent never uses this sign-in
# directly, only through the `claude` command.
#
# Claude Code prints a claude.com link and waits for the code the page shows
# after signing in. `script` gives it the terminal it wants; its input is a
# FIFO the dashboard's code is written into.
#   claude-login.sh start    install Claude Code if needed, start a sign-in
#   claude-login.sh code     pass on the code saved in $CODE_FILE
#   claude-login.sh cancel   stop a sign-in that is waiting
#   claude-login.sh status   check whether Claude Code is signed in
umask 077
DIR=/var/lib/sudo-claude-login
OUT=$DIR/out
IN=$DIR/in
STATUS=/var/lib/sudo-claude-login.status
CODE_FILE=/var/lib/sudo-claude-login.code
AUTH=/var/lib/sudo-claude-auth.json
INSTALLER=/usr/local/bin/sudo-install-devtools.sh

DEV_USER="$(getent passwd 1000 | cut -d: -f1)"
DEV_HOME="$(getent passwd 1000 | cut -d: -f6)"

find_claude() {
  for c in "$DEV_HOME/.npm-global/bin/claude" "$DEV_HOME/.local/bin/claude" /usr/local/bin/claude /usr/bin/claude; do
    [ -x "$c" ] && { echo "$c"; return; }
  done
}

say() { echo "$1" > "$STATUS"; chmod 644 "$STATUS"; }

write_auth() {   # installed signed_in plan
  python3 - "$AUTH" "$1" "$2" "$3" <<'PY'
import json, os, sys, time
path, installed, signed, plan = sys.argv[1:5]
tmp = path + ".tmp"
json.dump({"installed": installed == "1", "signed_in": signed == "1", "plan": plan,
           "checked": int(time.time())}, open(tmp, "w"))
os.chmod(tmp, 0o644)
os.replace(tmp, path)
PY
}

check_status() {
  local bin json signed plan
  bin="$(find_claude)"
  if [ -z "$bin" ] || [ -z "$DEV_USER" ]; then write_auth 0 0 ""; return 1; fi
  json="$(sudo -u "$DEV_USER" -H timeout 30 "$bin" auth status --json 2>/dev/null)"
  signed="$(printf '%s' "$json" | python3 -c 'import json,sys; print(1 if json.load(sys.stdin).get("loggedIn") else 0)' 2>/dev/null || echo 0)"
  plan="$(printf '%s' "$json" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("subscriptionType") or "")' 2>/dev/null)"
  write_auth 1 "$signed" "$plan"
  [ "$signed" = "1" ]
}

stop_running() {
  pkill -f "auth login --claudeai" 2>/dev/null || true
  pkill -f "sleep 901" 2>/dev/null || true
}

case "${1:-}" in
  status)
    check_status; exit 0 ;;
  cancel)
    stop_running; say cancelled; rm -rf "$DIR" "$CODE_FILE"; exit 0 ;;
  code)
    code="$(tr -d '\r\n' < "$CODE_FILE" 2>/dev/null)"
    rm -f "$CODE_FILE"
    [[ "$code" =~ ^[A-Za-z0-9#_.~-]{8,400}$ ]] || { echo "bad code"; exit 1; }
    [ -p "$IN" ] || { echo "no sign-in waiting"; exit 1; }
    say checking
    printf '%s\n' "$code" > "$IN"
    exit 0 ;;
  start) ;;
  *) echo "usage: $0 start|code|cancel|status"; exit 2 ;;
esac

[ -n "$DEV_USER" ] || { say failed; exit 1; }
stop_running
rm -rf "$DIR" "$CODE_FILE"
bin="$(find_claude)"
if [ -z "$bin" ]; then
  say installing
  [ -x "$INSTALLER" ] && "$INSTALLER" claude
  bin="$(find_claude)"
  [ -n "$bin" ] || { say install-failed; write_auth 0 0 ""; exit 1; }
fi
if check_status; then say ok; exit 0; fi

mkdir -p "$DIR"; chown "$DEV_USER:" "$DIR"; chmod 700 "$DIR"
mkfifo "$IN"; chown "$DEV_USER:" "$IN"
# Keeps the FIFO open, so Claude Code waits for the code instead of reading
# the end of its input.
sudo -u "$DEV_USER" sh -c "sleep 901 > '$IN'" &
say waiting
# 15 minutes to sign in; the link stops working before that anyway.
sudo -u "$DEV_USER" -H env TERM=dumb BROWSER=/bin/true \
  timeout 900 script -qefc "$bin auth login --claudeai" "$OUT" < "$IN" >/dev/null 2>&1
pkill -f "sleep 901" 2>/dev/null || true
if check_status; then
  say ok
  # The agent learns it can hand coding jobs over on its next settings
  # refresh; do that now.
  /usr/local/bin/sudo-configure-agent.sh >/dev/null 2>&1 || true
else
  [ "$(cat "$STATUS" 2>/dev/null)" = "cancelled" ] || say failed
fi
rm -rf "$DIR"
