#!/bin/bash
# reset-setup.sh — full "new user" reset, triggered from the dashboard.
#
# Same user-facing result as factory-reset.sh: Wi-Fi wiped, Sudo Setup hotspot
# back, onboarding cleared, so the next boot walks the whole
# Sudo Setup -> captive portal -> welcome -> chat flow from zero, exactly like
# a device out of the box.
#
# The ONE deliberate difference from factory-reset.sh: this does NOT tear down
# terminal access. sshd stays on, the installed dev key / password are left in
# place, and Claude Code in /home is untouched. That is what makes it testable
# over the network -- a full factory-reset would cut the very path you are
# using to drive the test. Use factory-reset.sh (SD card, off-device) for a
# genuine customer unit.
#
# Everything else is a true factory reset:
#   - all Wi-Fi profiles deleted, configured marker cleared -> hotspot returns
#   - onboarding answers AND saved API keys cleared from config.json
#   - remote-access / cloud markers cleared
#   - agent workspace wiped (identity/memory regenerated on next configure)
#   - dashboard disabled, hotspot + setup portal enabled
# The device reboots at the end; that reboot is owned by the caller
# (server.py schedules it), so this script is safe to run and watch.

set -uo pipefail

LOG=/var/log/sudo-reset-setup.log
BOOTLOG=/boot/firmware/reset-setup.log
exec >> "$LOG" 2>&1
trap 'tail -c 8000 "$LOG" > "$BOOTLOG" 2>/dev/null || true' EXIT
echo "=== reset-setup started $(date) ==="

# 1) Clear any one-shot boot hook left on cmdline. Belt-and-braces: a reset
#    must never plant a hook that could loop us back here.
CMDLINE=/boot/firmware/cmdline.txt
if [ -f "$CMDLINE" ]; then
    sed -i.bak \
        -e 's/ systemd\.run=[^ ]*//g' \
        -e 's/ systemd\.run_success_action=[^ ]*//g' \
        -e 's/ systemd\.unit=[^ ]*//g' \
        "$CMDLINE" 2>/dev/null || \
    sed -i \
        -e 's/ systemd\.run=[^ ]*//g' \
        -e 's/ systemd\.run_success_action=[^ ]*//g' \
        -e 's/ systemd\.unit=[^ ]*//g' \
        "$CMDLINE"
fi

# 2) Stop the services that own Wi-Fi / the portal / the bridge.
systemctl stop sudo-dashboard.service sudo-remote-access.service \
    wifi-setup.service raspi-hotspot.service sudo-openclaw-gateway.service \
    sudo-whatsapp-bridge.service 2>/dev/null || true
systemctl disable sudo-dashboard.service sudo-cloud-init.service \
    sudo-remote-access.service 2>/dev/null || true

# 3) Wipe ALL Wi-Fi / portal state so the hotspot comes back.
rm -f /var/lib/wifi-setup-configured /var/lib/wifi-setup-pending
rm -f /var/lib/sudo-cloud-registered /var/lib/sudo-remote-enabled
rm -f /etc/sudo/public_url /var/lib/sudo-remote-last-url
# A new owner must not inherit the community account.
rm -f /etc/sudo/community.json /etc/sudo/reports.json /var/lib/sudo-report-last.json

rfkill unblock wifi 2>/dev/null || true
nmcli radio wifi on 2>/dev/null || true
for con in $(nmcli -t -f NAME,TYPE connection show 2>/dev/null \
             | awk -F: '$2=="802-11-wireless" || $2=="wifi"{print $1}'); do
    echo "Deleting WiFi profile: $con"
    nmcli connection delete "$con" 2>/dev/null || true
done
for con in $(nmcli -t -f NAME,TYPE con show --active 2>/dev/null \
             | awk -F: '$2=="wifi"{print $1}'); do
    nmcli connection down "$con" 2>/dev/null || true
    nmcli connection delete "$con" 2>/dev/null || true
done

# 4) Clear onboarding answers AND owner keys — a factory unit must not inherit
#    either. Mirrors factory-reset.sh's key list exactly.
python3 - <<'PY' || true
import json, os
path = "/opt/sudo/config.json"
data = {}
if os.path.isfile(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}
for key in (
    "profile_done", "user_name", "agent_name", "personality",
    "model", "remote_access", "pico_token", "theme",
    "exec_enabled", "ssh_enabled", "ssh_auth",
    "openrouter_key_source", "user_openrouter_key", "composio_api_key",
    "openrouter_key", "brain", "chatgpt_signed_in",
    "composio_enabled", "routing_mode", "prefer_local",
    # Added since: keys, linked numbers and choices a new owner must not inherit.
    "provider_keys", "github_token", "github_username", "github_enabled", "telegram", "problem_reports", "problem_reports_auto", "problem_reports_notice_seen",
    "whatsapp_mode", "whatsapp_numbers", "whatsapp_owner_number",
    "whatsapp_read_others", "whatsapp_in_summary",
    "full_access_enabled", "subagent_enabled", "skills_enabled",
    "agent_language", "ui_language", "dashboard_session",
    "spend_enabled", "spend_max_per_day", "spend_max_per_minute", "spend_cooldown_min",
    "remote_password_enabled", "balance_usd", "subscription_status", "voice_gemini_key",
    # Missing until 1.0.42: the owner's time zone, check-ins switch, app
    # layout and the welcome's place.
    "timezone", "timezone_pinned", "checkins_enabled", "apps_archived", "welcome_pending",
    "spend_usd_day", "spend_usd_month", "privacy_scrub",
):
    data.pop(key, None)
os.makedirs("/opt/sudo", exist_ok=True)
with open(path, "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2)
os.chmod(path, 0o600)
print("kept:", sorted(data.keys()))
PY

# 5) Wipe the agent workspace. It is regenerated
#    from templates on the next successful configure.
rm -rf /opt/sudo/agent-workspace /var/lib/sudo-agent-files.json /opt/sudo/whatsapp-contacts.json /opt/sudo/home
# Voice calls: the sidecar is a linked device on the agent's WhatsApp; a new
# owner must not inherit it (or the last owner's number it answers).
/usr/local/bin/sudo-voice-calls.sh remove 2>/dev/null || true
# The last owner's Tailscale: sign the device out of their network.
/usr/local/bin/sudo-tailscale.sh disconnect 2>/dev/null || true
mkdir -p /opt/sudo/agent-workspace
rm -rf /opt/sudo/picoclaw   # left by older versions
rm -rf /opt/sudo/openclaw
rm -f /etc/sudo/agent.env
rm -f /opt/sudo/dashboard-chat.json
rm -f /opt/sudo/privacy-map.json /opt/sudo/local-chat.json   # stand-ins and on-device chat of the last owner
# The rest of what belonged to the last owner: their dashboard password (a
# new random one is made when the dashboard next starts), home-screen icon and
# theme, the old WhatsApp bridge's login, spending and usage counters, and
# channel state. The on-device models stay: a new owner should not wait for
# a download the last one already sat through.
rm -f /etc/sudo/dashboard_password /etc/sudo/dashboard_password.hash /etc/sudo/dashboard_credentials.txt
rm -f /opt/sudo/app-icon.json /opt/sudo/app-icon.png /opt/sudo/theme.css /opt/sudo/overlay.js
rm -rf /opt/sudo/whatsapp-auth
# Apps the agent built for the last owner (sudo-app.sh) hold their data.
for u in /etc/systemd/system/sudo-app-*.service; do
  [ -e "$u" ] || continue
  systemctl disable --now "$(basename "$u")" 2>/dev/null || true
  rm -f "$u"
done
rm -rf /opt/sudo/apps
rm -f /opt/sudo/whatsapp-activity.json /opt/sudo/whatsapp-observer.json /opt/sudo/background-runs.json
rm -f /opt/sudo/spend.json /opt/sudo/spend-usd.json /opt/sudo/spend-paused.json
rm -f /var/lib/sudo-usage.json /var/lib/sudo-channel-alert.json /var/lib/sudo-telegram-offset \
      /var/lib/sudo-openclaw-whatsapp-status.json /var/lib/sudo-whatsapp-status.json

# Terminal access the owner turned on in Settings (a password, or a key they
# added) goes too. A developer key installed from the card (--dev) is not
# touched -- see the header -- since that one is how this reset gets tested.
if [ -f /etc/sudo/ssh_password ] || [ -f /etc/ssh/sshd_config.d/05-sudo-user.conf ]; then
    /usr/local/bin/sudo-setup-ssh.sh disable 2>/dev/null || true
fi
# The Pi password's saved copy goes too. On a device set up since 1.0.62,
# sudo-first-password.service then gives the account a new random password
# on the next boot, so a new owner never inherits the last one's.
rm -f /etc/sudo/ssh_password /etc/sudo/ssh_key_pending

# NOTE: no dev-key SSH teardown here on purpose — see the header.
# factory-reset.sh owns that, and only for a device that is truly leaving.

# 6) Bring the first-run services back the way install-factory.sh arranges
#    them for an unconfigured device: hotspot + portal on, dashboard off.
# The ad blocker (Home app) answers DNS on port 53 on every address. The
# setup hotspot needs that port for its own DNS, and with it taken the
# hotspot never comes up: no "Sudo Setup" network at all. It was the last
# owner's anyway.
systemctl disable --now sudo-adguard.service 2>/dev/null || true
raspi-config nonint do_wifi_country "${SUDO_WIFI_COUNTRY:-US}" 2>/dev/null || true
systemctl restart NetworkManager 2>/dev/null || true
sleep 6
systemctl enable raspi-hotspot.service wifi-setup.service 2>/dev/null || true
systemctl restart raspi-hotspot.service 2>/dev/null || true
sleep 5
systemctl restart wifi-setup.service 2>/dev/null || true

ip addr show wlan0 2>/dev/null | grep -q 192.168.4.1 \
    && echo "hotspot back at 192.168.4.1" \
    || echo "hotspot not up yet — will retry on reboot"

echo "=== reset-setup complete — rebooting $(date) ==="
echo "Hotspot: Sudo Setup (open) -> http://192.168.4.1/"
sync
