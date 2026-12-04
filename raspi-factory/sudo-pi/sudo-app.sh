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
#   sudo-app.sh builtin [--no-start]         install or update the apps every Sudo comes with
#
# Built-in apps (Book, Dec 2026) ship in /opt/sudo-openclaw/builtin-apps/ and
# are installed here like any other app, data kept across updates. Their
# code is only refreshed while it is still exactly what was shipped: if the
# agent changed one for the owner, the change stays. Removing one keeps it
# removed (.skip-<slug>) until a setup reset.
set -uo pipefail
APPS=/opt/sudo/apps
USERNAME=sudoapps
PORT_FIRST=9100
PORT_LAST=9199
BUILTIN_SRC="${SUDO_BUILTIN_APPS:-/opt/sudo-openclaw/builtin-apps}"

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

# A short fingerprint of an app's code (not its data or app.json).
code_hash() {
  ( cd "$1" && find . -type f ! -name app.json ! -path './data/*' ! -path '*/__pycache__/*' -print0       | sort -z | xargs -0 -r sha256sum ) | sha256sum | cut -c1-16
}

# App code belongs to the device's own user, so Claude Code (which runs as
# that user, on the owner's Claude plan) can build and change it. Saved data
# stays with sudoapps, and the app itself still runs as sudoapps.
code_owner() {   # $1 = app dir
  local dev
  dev="$(getent passwd 1000 | cut -d: -f1)"
  [ -n "$dev" ] || return 0
  chown "$dev:" "$1" 2>/dev/null
  find "$1" -mindepth 1 -maxdepth 1 ! -name data ! -name app.json -exec chown -R "$dev:" {} + 2>/dev/null
}

copy_code() {   # $1 = source dir, $2 = destination dir
  tar -C "$1" --exclude=./data --exclude=./app.json --exclude='__pycache__' -cf - . | tar -C "$2" --no-same-owner -xf -
  chmod -R a+rX "$2"
}

# Write app.json from the shipped one, keeping this device's port and date.
builtin_meta() {   # $1 = source app.json, $2 = dest app.json, $3 = port, $4 = hash
  python3 - "$@" <<'PY'
import json, os, sys, time
src, dst, port, h = sys.argv[1:5]
meta = json.load(open(src, encoding="utf-8"))
old = {}
if os.path.exists(dst):
    try:
        old = json.load(open(dst, encoding="utf-8"))
    except ValueError:
        old = {}
meta.update(port=int(port), builtin=True, builtin_hash=h, created=old.get("created") or int(time.time()))
meta.setdefault("start", "/usr/bin/python3 server.py")
tmp = dst + ".tmp"
json.dump(meta, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
os.replace(tmp, dst)
PY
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
    code_owner "$APPS/$slug"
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
  builtin)
    nostart=""; [ "${2:-}" = "--no-start" ] && nostart=1
    [ -d "$BUILTIN_SRC" ] || { echo "no built-in apps at $BUILTIN_SRC"; exit 0; }
    ensure_user
    rc=0
    for src in "$BUILTIN_SRC"/*/; do
      src="${src%/}"; s="$(basename "$src")"
      [ -f "$src/app.json" ] || continue
      [[ "$s" =~ ^[a-z0-9][a-z0-9-]{1,29}$ ]] || continue
      if [ -e "$APPS/.skip-$s" ]; then echo "$s: removed by the owner, left out"; continue; fi
      dst="$APPS/$s"; ship="$(code_hash "$src")"; changed=""
      if [ -f "$dst/app.json" ]; then
        if [ "$(meta "$s" builtin)" != "True" ]; then
          echo "$s: the owner already has an app of that name, left alone"; continue
        fi
        have="$(meta "$s" builtin_hash)"; cur="$(code_hash "$dst")"
        if [ "$cur" != "$have" ]; then
          echo "$s: changed on this device, keeping that version"
        elif [ "$ship" != "$have" ]; then
          copy_code "$src" "$dst"; builtin_meta "$src/app.json" "$dst/app.json" "$(meta "$s" port)" "$ship"
          echo "$s: updated"; changed=1
        fi
      else
        port="$(free_port)"
        mkdir -p "$dst/data"
        copy_code "$src" "$dst"
        builtin_meta "$src/app.json" "$dst/app.json" "$port" "$ship"
        echo "$s: installed on port $port"; changed=1
      fi
      code_owner "$dst"
      mkdir -p "$dst/data"; chown -R "$USERNAME:$USERNAME" "$dst/data"; chmod 750 "$dst/data"
      if [ -n "$nostart" ]; then
        write_unit "$s"; systemctl daemon-reload 2>/dev/null; systemctl enable "sudo-app-$s.service" >/dev/null 2>&1 || true
      elif [ -n "$changed" ] || ! systemctl is-active --quiet "sudo-app-$s.service"; then
        "$0" start "$s" >/dev/null || { echo "$s: did not start"; rc=1; }
      fi
    done
    exit $rc ;;
  remove)
    valid_slug "$slug"; [ -d "$APPS/$slug" ] || die "no app called $slug"
    [ "$(meta "$slug" builtin)" = "True" ] && touch "$APPS/.skip-$slug"
    systemctl disable --now "sudo-app-$slug.service" 2>/dev/null
    rm -f "/etc/systemd/system/sudo-app-$slug.service"; systemctl daemon-reload
    mkdir -p "$APPS/.removed"; mv "$APPS/$slug" "$APPS/.removed/$slug-$(date +%s)"
    echo "removed $slug (its folder and data are kept in $APPS/.removed/)" ;;
  *)
    sed -n '2,31p' "$0"; exit 2 ;;
esac
