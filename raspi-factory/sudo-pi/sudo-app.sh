#!/bin/bash
# sudo-app.sh — apps the agent builds for the owner ("Create your own" in the
# Apps tab).
#
# Each app is a folder /opt/sudo/apps/<slug>/ with app.json and its code. It
# runs as its own service under the unprivileged user "sudoapps", may only
# talk to this device (127.0.0.1), and can write only to its data/ folder.
# The dashboard serves it at /apps/<slug>/ behind the dashboard's own
# password, so it opens at home, over the Sudo link and over Tailscale, and
# it is listed in the Apps tab.
#
# Before this, an agent asked for a book editor wrote its own root service
# open to the whole home network on plain http, reachable only at home, and
# missing from the Apps tab (Dec 2026).
#
# Usage:
#   sudo-app.sh new <slug> "<Name>" [icon]   make the folder, pick a port, print the details
#   sudo-app.sh start <slug>                 (re)write the service and start it; checks it answers
#   sudo-app.sh restart|stop <slug>
#   sudo-app.sh logs <slug>
#   sudo-app.sh list
#   sudo-app.sh remove <slug>                stop it and move the folder to /opt/sudo/apps/.removed/
set -uo pipefail
APPS=/opt/sudo/apps
USERNAME=sudoapps
PORT_FIRST=9100
PORT_LAST=9199

die() { echo "error: $*" >&2; exit 1; }
valid_slug() { [[ "$1" =~ ^[a-z0-9][a-z0-9-]{1,29}$ ]] || die "the app name in the address must be 2-30 lowercase letters, numbers or hyphens"; }
meta() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get(sys.argv[2], ""))' "$APPS/$1/app.json" "$2"; }

ensure_user() {
  id "$USERNAME" >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin "$USERNAME"
  mkdir -p "$APPS"; chmod 755 "$APPS"
}

free_port() {
  local used p
  used="$(cat "$APPS"/*/app.json 2>/dev/null | grep -o '"port": *[0-9]*' | grep -o '[0-9]*$')"
  for ((p = PORT_FIRST; p <= PORT_LAST; p++)); do
    grep -qx "$p" <<<"$used" && continue
    ss -ltn "( sport = :$p )" | grep -q LISTEN && continue
    echo "$p"; return
  done
  die "no free port left for apps"
}

write_unit() {
  local slug="$1" dir="$APPS/$1" port start
  port="$(meta "$slug" port)"; start="$(meta "$slug" start)"
  [ -n "$start" ] || start="/usr/bin/python3 server.py"
  cat > "/etc/systemd/system/sudo-app-$slug.service" <<EOF
[Unit]
Description=Sudo app: $(meta "$slug" name)
After=network.target

[Service]
User=$USERNAME
Group=$USERNAME
WorkingDirectory=$dir
Environment=PORT=$port
Environment=HOST=127.0.0.1
Environment=APP_DATA=$dir/data
Environment=BASE_PATH=/apps/$slug/
ExecStart=$start
Restart=on-failure
RestartSec=3
# Only this device may reach it; the dashboard passes requests through.
IPAddressAllow=localhost
IPAddressDeny=any
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=$dir/data
MemoryMax=300M

[Install]
WantedBy=multi-user.target
EOF
}

cmd="${1:-}"; slug="${2:-}"
case "$cmd" in
  new)
    valid_slug "$slug"; name="${3:-$slug}"; icon="${4:-▦}"
    [ -e "$APPS/$slug" ] && die "an app called $slug already exists (use start to run it again)"
    ensure_user
    port="$(free_port)"
    mkdir -p "$APPS/$slug/data"
    chown "$USERNAME:$USERNAME" "$APPS/$slug/data"; chmod 750 "$APPS/$slug/data"
    python3 - "$APPS/$slug/app.json" "$slug" "$name" "$icon" "$port" <<'PY'
import json, sys, time
path, slug, name, icon, port = sys.argv[1:6]
json.dump({"slug": slug, "name": name, "icon": icon, "port": int(port),
           "start": "/usr/bin/python3 server.py", "created": int(time.time())},
          open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
PY
    cat <<EOF
App folder: $APPS/$slug   (write the code here; keep the user's data in $APPS/$slug/data)
Port: $port — listen on 127.0.0.1:\$PORT only (env PORT and HOST are set for you)
It will be served at /apps/$slug/ — use RELATIVE links only (href="chapter/3", not "/chapter/3")
Start command: $(meta "$slug" start)   (change "start" in app.json if it needs another)
Next: write the code, then run: sudo-app.sh start $slug
EOF
    ;;
  start|restart)
    valid_slug "$slug"; [ -f "$APPS/$slug/app.json" ] || die "no app called $slug (make it with: sudo-app.sh new)"
    ensure_user
    mkdir -p "$APPS/$slug/data"; chown -R "$USERNAME:$USERNAME" "$APPS/$slug/data"
    write_unit "$slug"
    systemctl daemon-reload
    systemctl enable "sudo-app-$slug.service" >/dev/null 2>&1
    systemctl restart "sudo-app-$slug.service"
    port="$(meta "$slug" port)"
    for _ in $(seq 1 20); do
      code="$(curl -s -o /dev/null -m 3 -w '%{http_code}' "http://127.0.0.1:$port/" || true)"
      if [ -n "$code" ] && [ "$code" != "000" ]; then
        echo "running: answered HTTP $code on port $port"
        echo "Owner opens it at /apps/$slug/ on the dashboard (also listed in the Apps tab)."
        echo "Check it: sudo-screenshot http://127.0.0.1/apps/$slug/ /tmp/$slug.png 390 844"
        exit 0
      fi
      sleep 1
    done
    echo "NOT answering on port $port. Last log lines:"
    journalctl -u "sudo-app-$slug.service" -n 30 --no-pager -o cat
    exit 1
    ;;
  stop)
    valid_slug "$slug"; systemctl disable --now "sudo-app-$slug.service" ;;
  logs)
    valid_slug "$slug"; journalctl -u "sudo-app-$slug.service" -n 80 --no-pager -o cat ;;
  list)
    for f in "$APPS"/*/app.json; do
      [ -f "$f" ] || continue
      s="$(basename "$(dirname "$f")")"
      printf '%s\t%s\t%s\n' "$s" "$(meta "$s" name)" "$(systemctl is-active "sudo-app-$s.service" 2>/dev/null)"
    done ;;
  remove)
    valid_slug "$slug"; [ -d "$APPS/$slug" ] || die "no app called $slug"
    systemctl disable --now "sudo-app-$slug.service" 2>/dev/null
    rm -f "/etc/systemd/system/sudo-app-$slug.service"; systemctl daemon-reload
    mkdir -p "$APPS/.removed"; mv "$APPS/$slug" "$APPS/.removed/$slug-$(date +%s)"
    echo "removed $slug (its folder and data are kept in $APPS/.removed/)" ;;
  *)
    sed -n '2,24p' "$0"; exit 2 ;;
esac
