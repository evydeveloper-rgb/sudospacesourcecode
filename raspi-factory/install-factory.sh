#!/bin/bash
# Factory install — called from firstrun.sh, repair-portal.sh, factory-reset.sh,
# and by install.sh on a machine that already runs Linux (SUDO_SRC = a folder
# laid out like the card's boot partition, from prepare-sd.sh --stage).

AP_IP="192.168.4.1"
BOOT="${SUDO_SRC:-/boot/firmware}"
# "linux" when install.sh put sudo on a machine that was already online (a PC,
# a Jetson, a server); empty on a Sudo card. Kept across reinstalls.
INSTALL_KIND="$(cat /etc/sudo/install-kind 2>/dev/null || true)"

echo "=== install-factory $(date) ==="

# ── WiFi setup portal ────────────────────────────────────────────────────────
mkdir -p /opt/wifi-setup/templates
cp "${BOOT}/wifi-setup/app.py" /opt/wifi-setup/
cp "${BOOT}/wifi-setup/templates/"*.html /opt/wifi-setup/templates/
cp "${BOOT}/wifi-setup/templates/brand.css" /opt/wifi-setup/templates/
mkdir -p /opt/wifi-setup/assets/fonts
cp "${BOOT}/wifi-setup/assets/"*.css /opt/wifi-setup/assets/
cp "${BOOT}/wifi-setup/assets/sudo-wordmark.svg" /opt/wifi-setup/assets/
cp "${BOOT}/wifi-setup/assets/fonts/"*.woff2 /opt/wifi-setup/assets/fonts/

# ── Sudo Dashboard (served after WiFi is configured) ─────────────────────────
mkdir -p /opt/sudo-dashboard
cp "${BOOT}/sudo-dashboard/index.html" /opt/sudo-dashboard/
cp "${BOOT}/sudo-dashboard/"*.py /opt/sudo-dashboard/
cp "${BOOT}/sudo-dashboard/app.css" /opt/sudo-dashboard/
cp "${BOOT}/sudo-dashboard/i18n.js" /opt/sudo-dashboard/
cp "${BOOT}/sudo-dashboard/manifest.json" /opt/sudo-dashboard/
cp "${BOOT}/sudo-dashboard/"*.svg /opt/sudo-dashboard/
cp "${BOOT}/sudo-dashboard/"*.png /opt/sudo-dashboard/ 2>/dev/null || true

# ── WhatsApp bridge (source only -- npm install happens on demand, once
# there is internet to fetch it with; see sudo-pi/install-whatsapp-bridge.sh)
mkdir -p /opt/whatsapp-bridge /opt/sudo/whatsapp-auth /opt/sudo/whatsapp
cp "${BOOT}/whatsapp-bridge/package.json" /opt/whatsapp-bridge/
cp "${BOOT}/whatsapp-bridge/bridge.js" /opt/whatsapp-bridge/

mkdir -p /opt/sudo/agent-workspace
# A fresh install or reset is asked about problem reports (opt-in); only
# devices updated from before reports existed -- the beta testers -- get
# them on by default (configure-agent.sh).
mkdir -p /var/lib && touch /var/lib/sudo-reports-beta-migration

# ── OpenClaw (the agent) ─────────────────────────────────────────────────────
# The package itself lands in /opt/openclaw via install-openclaw.sh; Sudo's own
# parts ship here: the base settings, the model list, the agent's workspace
# templates (configure-agent.sh renders them into /opt/sudo/agent-workspace)
# and Sudo's plugins.
mkdir -p /opt/sudo-openclaw /opt/sudo/openclaw
if [ -f "${BOOT}/openclaw/openclaw.base.json" ]; then
    cp "${BOOT}/openclaw/openclaw.base.json" /opt/sudo-openclaw/
fi
[ -f "${BOOT}/openclaw/models.json" ] && cp "${BOOT}/openclaw/models.json" /opt/sudo-openclaw/
if [ -d "${BOOT}/openclaw/workspace" ]; then
    rm -rf /opt/sudo-openclaw/workspace
    cp -r "${BOOT}/openclaw/workspace" /opt/sudo-openclaw/
fi
# Sudo's own OpenClaw plugins (sudo-contacts: who the agent may message).
if [ -d "${BOOT}/openclaw/plugins" ]; then
    cp -r "${BOOT}/openclaw/plugins" /opt/sudo-openclaw/
fi
cp "${BOOT}/sudo-pi/configure-openclaw.sh" /usr/local/bin/sudo-configure-openclaw.sh
cp "${BOOT}/sudo-pi/install-openclaw.sh" /usr/local/bin/sudo-install-openclaw.sh
cp "${BOOT}/sudo-pi/install-openclaw-whatsapp.sh" /usr/local/bin/sudo-install-openclaw-whatsapp.sh
cp "${BOOT}/sudo-pi/composio-relay.py" /usr/local/bin/sudo-composio-relay.py
cp "${BOOT}/sudo-pi/privacy-relay.py" /usr/local/bin/sudo-privacy-relay.py
chmod +x /usr/local/bin/sudo-privacy-relay.py
chmod +x /usr/local/bin/sudo-configure-openclaw.sh /usr/local/bin/sudo-install-openclaw.sh /usr/local/bin/sudo-install-openclaw-whatsapp.sh /usr/local/bin/sudo-composio-relay.py

# First boot with Wi-Fi: install OpenClaw from the bundle on the card (or npm
# if the card has none). Until then the chat says the agent is setting up.
# Stops running once OpenClaw is in place.
cat > /etc/systemd/system/sudo-openclaw-install.service << 'EOF'
[Unit]
Description=Install OpenClaw (Sudo's agent brain)
After=network-online.target NetworkManager.service
Wants=network-online.target
ConditionPathExists=/var/lib/wifi-setup-configured
ConditionPathExists=!/opt/openclaw/node_modules/.bin/openclaw

[Service]
Type=oneshot
ExecStart=/usr/local/bin/sudo-install-openclaw.sh
Environment=HOME=/root
TimeoutStartSec=1800
SuccessExitStatus=0 1

[Install]
WantedBy=multi-user.target
EOF
systemctl enable sudo-openclaw-install.service 2>/dev/null || true

# Moving an existing OpenClaw agent in (prepare-sd.sh --import). The package
# waits on the boot partition until OpenClaw is installed, then the importer
# moves the agent in and deletes it from the card. Retries until done.
cp "${BOOT}/sudo-pi/import-openclaw.sh" /usr/local/bin/sudo-import-openclaw.sh
chmod +x /usr/local/bin/sudo-import-openclaw.sh
if [ -f "${BOOT}/import/openclaw-import.tar.gz" ]; then
cat > /etc/systemd/system/sudo-openclaw-import.service << 'EOF'
[Unit]
Description=Move an existing OpenClaw agent into this Sudo
After=sudo-openclaw-install.service network-online.target
Wants=network-online.target
ConditionPathExists=!/var/lib/sudo-openclaw-imported

[Service]
Type=simple
ExecStart=/usr/local/bin/sudo-import-openclaw.sh
Environment=HOME=/root
Restart=on-failure
RestartSec=60

[Install]
WantedBy=multi-user.target
EOF
systemctl enable sudo-openclaw-import.service 2>/dev/null || true
fi

cat > /etc/systemd/system/sudo-openclaw-gateway.service << 'EOF'
[Unit]
Description=OpenClaw Gateway (Sudo)
After=network-online.target sudo-cloud-init.service
Wants=network-online.target
ConditionPathExists=/opt/sudo/openclaw/openclaw.json

[Service]
Type=simple
Environment=HOME=/root
Environment=OPENCLAW_STATE_DIR=/opt/sudo/openclaw
Environment=OPENCLAW_CONFIG_PATH=/opt/sudo/openclaw/openclaw.json
WorkingDirectory=/opt/sudo/agent-workspace
ExecStart=/opt/openclaw/node_modules/.bin/openclaw gateway run --port 18790
Restart=on-failure
RestartSec=5
RestartPreventExitStatus=78
User=root

[Install]
WantedBy=multi-user.target
EOF

# ── cloudflared (remote link, bundled on the card) ──────────────────────────
if [ -f "${BOOT}/cloudflared/cloudflared" ]; then
    cp "${BOOT}/cloudflared/cloudflared" /usr/local/bin/cloudflared
    chmod +x /usr/local/bin/cloudflared
fi
cp "${BOOT}/sudo-pi/configure-agent.sh" /usr/local/bin/sudo-configure-agent.sh
# The old name, for anything that still calls it (a shim to the new one).
cp "${BOOT}/sudo-pi/configure-picoclaw.sh" /usr/local/bin/sudo-configure-picoclaw.sh
chmod +x /usr/local/bin/sudo-configure-agent.sh /usr/local/bin/sudo-configure-picoclaw.sh

# ── Sudo cloud / device identity ─────────────────────────────────────────────
mkdir -p /opt/sudo /etc/sudo /opt/sudo-pi

# Sudo-managed credits + cloud registration are OPT-IN and OFF by default: the
# box ships zero-cloud, the owner pastes their own API key. Set SUDO_BILLING=1
# in the environment to build a device that can use Sudo credits -- that flips
# on the cloud-registration unit and the dashboard billing card. Recorded here
# so the wifi app, the init script and the dashboard all agree.
SUDO_BILLING="${SUDO_BILLING:-0}"
case "${SUDO_BILLING}" in
    1|true|yes|on) BILLING_ON=1 ;;
    *)            BILLING_ON=0 ;;
esac
if [ "${BILLING_ON}" = "1" ]; then
    echo "billing=1" > /etc/sudo/billing-enabled
else
    echo "billing=0" > /etc/sudo/billing-enabled
fi
cp "${BOOT}/sudo-pi/device-id.sh" /usr/local/bin/sudo-device-id.sh
cp "${BOOT}/sudo-pi/device-secrets.sh" /usr/local/bin/sudo-device-secrets.sh
cp "${BOOT}/sudo-pi/cloud-init.sh" /usr/local/bin/sudo-cloud-init.sh
cp "${BOOT}/sudo-pi/setup-remote-access.sh" /usr/local/bin/sudo-remote-access.sh
cp "${BOOT}/sudo-pi/install-devtools.sh" /usr/local/bin/sudo-install-devtools.sh
cp "${BOOT}/sudo-pi/sudo-screenshot" /usr/local/bin/sudo-screenshot
cp "${BOOT}/sudo-pi/sudo-app.sh" /usr/local/bin/sudo-app.sh
chmod +x /usr/local/bin/sudo-app.sh
# The apps every Sudo comes with (Book). Installed now so the Apps tab has
# them from the first look; their service starts on the next boot.
if [ -d "${BOOT}/openclaw/builtin-apps" ]; then
  mkdir -p /opt/sudo-openclaw
  rm -rf /opt/sudo-openclaw/builtin-apps
  cp -r "${BOOT}/openclaw/builtin-apps" /opt/sudo-openclaw/
  /usr/local/bin/sudo-app.sh builtin --no-start || true
fi
chmod +x /usr/local/bin/sudo-screenshot
cp "${BOOT}/sudo-pi/migrate-config.py" /usr/local/bin/sudo-migrate-config.py
chmod +x /usr/local/bin/sudo-migrate-config.py
cp "${BOOT}/sudo-pi/setup-ssh.sh" /usr/local/bin/sudo-setup-ssh.sh
cp "${BOOT}/sudo-pi/first-password.sh" /usr/local/bin/sudo-first-password.sh
cp "${BOOT}/sudo-pi/install-local-model.sh" /usr/local/bin/sudo-install-local-model.sh
cp "${BOOT}/sudo-pi/set-hostname.sh" /usr/local/bin/sudo-set-hostname.sh
cp "${BOOT}/sudo-pi/set-timezone.sh" /usr/local/bin/sudo-set-timezone.sh
cp "${BOOT}/sudo-pi/hardware-profile.py" /usr/local/bin/sudo-hardware-profile.py
chmod +x /usr/local/bin/sudo-hardware-profile.py
# Its table of which model goes on which hardware (local-model-picks.py).
cp "${BOOT}/sudo-pi/local-model-picks.py" /usr/local/bin/sudo-local-model-picks.py
cp "${BOOT}/sudo-pi/problem-report.py" /usr/local/bin/sudo-problem-report.py
# WhatsApp voice calls: set up only when the owner turns them on (Channels).
cp "${BOOT}/sudo-pi/voice-calls.sh" /usr/local/bin/sudo-voice-calls.sh
cp "${BOOT}/sudo-pi/voice-bridge.py" /usr/local/bin/sudo-voice-bridge.py
cp "${BOOT}/sudo-pi/voice-call.py" /usr/local/bin/sudo-voice-call.py
# The owner's own Tailscale, when they connect it (Settings).
cp "${BOOT}/sudo-pi/tailscale.sh" /usr/local/bin/sudo-tailscale.sh
chmod +x /usr/local/bin/sudo-tailscale.sh
chmod +x /usr/local/bin/sudo-voice-calls.sh /usr/local/bin/sudo-voice-bridge.py /usr/local/bin/sudo-voice-call.py
chmod +x /usr/local/bin/sudo-problem-report.py
cp "${BOOT}/sudo-pi/notify-owner.sh" /usr/local/bin/sudo-notify-owner.sh
cp "${BOOT}/sudo-pi/chatgpt-login.sh" /usr/local/bin/sudo-chatgpt-login.sh
chmod +x /usr/local/bin/sudo-chatgpt-login.sh
cp "${BOOT}/sudo-pi/claude-login.sh" /usr/local/bin/sudo-claude-login.sh
chmod +x /usr/local/bin/sudo-claude-login.sh
cp "${BOOT}/sudo-pi/install-adguard.sh" /usr/local/bin/sudo-install-adguard.sh
cp "${BOOT}/sudo-pi/home.py" /usr/local/bin/sudo-home.py
chmod +x /usr/local/bin/sudo-notify-owner.sh /usr/local/bin/sudo-install-adguard.sh /usr/local/bin/sudo-home.py
cp "${BOOT}/sudo-pi/wifi.sh" /usr/local/bin/sudo-wifi.sh
cp "${BOOT}/sudo-pi/install-whatsapp-bridge.sh" /usr/local/bin/sudo-install-whatsapp-bridge.sh
cp "${BOOT}/sudo-pi/unlink-whatsapp.sh" /usr/local/bin/sudo-unlink-whatsapp.sh
cp "${BOOT}/sudo-pi/sudo-curate.sh" /usr/local/bin/sudo-curate.sh
cp "${BOOT}/sudo-pi/spend-guard.py" /usr/local/bin/sudo-spend-guard.py
cp "${BOOT}/sudo-pi/openclaw-dist-patches.py" /usr/local/bin/sudo-openclaw-dist-patches.py
cp "${BOOT}/sudo-pi/sudo-update.sh" /usr/local/bin/sudo-update.sh
cp "${BOOT}/sudo-pi/reset-setup.sh" /usr/local/bin/sudo-reset-setup.sh
cp "${BOOT}/sudo-pi/sudo-autoupdate.sh" /usr/local/bin/sudo-autoupdate.sh
cp "${BOOT}/sudo-pi/trigger-cloud-init.py" /opt/sudo-pi/
# The bundle this device was built from, kept on-device as the update baseline.
# Lets an update (or a rollback) apply over Wi-Fi without a network round-trip.
if [ -f "${BOOT}/sudo-factory.tar.gz" ]; then
    cp "${BOOT}/sudo-factory.tar.gz" /usr/local/bin/sudo-factory.tar.gz
    [ -f "${BOOT}/sudo-factory.sha256" ] && cp "${BOOT}/sudo-factory.sha256" /usr/local/bin/sudo-factory.sha256
    tr -d ' \t\r\n' < "${BOOT}/sudo-factory.tar.gz.ver" > /opt/sudo/version 2>/dev/null \
        || printf '%s\n' "1.0.0" > /opt/sudo/version
    chmod 644 /opt/sudo/version 2>/dev/null || true
fi
# Cards prepared from a PC carry no bundle, only the version they were built
# from. That is the code this run just installed, so it wins over whatever an
# earlier update recorded: a reset from a newer card used to keep reporting the
# old version (and the updater compared against it).
if [ ! -f "${BOOT}/sudo-factory.tar.gz" ] && [ -f "${BOOT}/sudo-version" ]; then
    tr -d ' \t\r\n' < "${BOOT}/sudo-version" > /opt/sudo/version
    chmod 644 /opt/sudo/version 2>/dev/null || true
fi
chmod +x /usr/local/bin/sudo-device-id.sh \
         /usr/local/bin/sudo-device-secrets.sh \
         /usr/local/bin/sudo-cloud-init.sh \
         /usr/local/bin/sudo-remote-access.sh \
         /usr/local/bin/sudo-install-devtools.sh \
         /usr/local/bin/sudo-setup-ssh.sh \
         /usr/local/bin/sudo-first-password.sh \
         /usr/local/bin/sudo-install-local-model.sh \
         /usr/local/bin/sudo-set-hostname.sh \
         /usr/local/bin/sudo-set-timezone.sh \
         /usr/local/bin/sudo-wifi.sh \
         /usr/local/bin/sudo-install-whatsapp-bridge.sh \
         /usr/local/bin/sudo-unlink-whatsapp.sh \
\
         /usr/local/bin/sudo-curate.sh \
         /usr/local/bin/sudo-spend-guard.py \
         /usr/local/bin/sudo-update.sh \
         /usr/local/bin/sudo-reset-setup.sh /usr/local/bin/sudo-autoupdate.sh

if [ -f "${BOOT}/sudo-api/api.url.default" ] && [ "${BILLING_ON}" = "1" ]; then
    cp "${BOOT}/sudo-api/api.url.default" /etc/sudo/api.url
fi

# Offline secrets (device_secret + dashboard password) — NO internet needed
/usr/local/bin/sudo-device-id.sh >/dev/null 2>&1 || true
/usr/local/bin/sudo-device-secrets.sh >/dev/null 2>&1 || true

# Remote access uses Cloudflare Quick Tunnel (no domain / no API token on device)
mkdir -p /var/lib/sudo-cloudflared-quick
rm -f /etc/sudo/cloudflare.conf "${BOOT}/sudo-pi/cloudflare.conf" 2>/dev/null || true
echo "Remote access: Quick Tunnel (trycloudflare.com) — no domain required"

# ── Captive portal DNS (hotspot only) ───────────────────────────────────────
# Points every name at the setup page, for every NetworkManager shared
# connection -- right on a Sudo box, wrong on someone's PC, where it would
# break their own connection sharing. Not written there (and removed).
if [ "$INSTALL_KIND" = "linux" ]; then
    rm -f /etc/NetworkManager/dnsmasq-shared.d/raspi-captive.conf
else
    mkdir -p /etc/NetworkManager/dnsmasq-shared.d
    cat > /etc/NetworkManager/dnsmasq-shared.d/raspi-captive.conf << EOF
address=/#/${AP_IP}
EOF
fi

# ── WiFi setup service (only before first WiFi config) ───────────────────────
cat > /etc/systemd/system/wifi-setup.service << 'EOF'
[Unit]
Description=Sudo WiFi Setup Portal
After=NetworkManager.service
Wants=NetworkManager.service
ConditionPathExists=!/var/lib/wifi-setup-configured

[Service]
Type=simple
ExecStart=/usr/bin/python3 /opt/wifi-setup/app.py
Restart=always
RestartSec=2
User=root
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

# ── WhatsApp bridge -- disabled until someone actually connects WhatsApp.
# install-whatsapp-bridge.sh is what runs `systemctl enable --now` on this;
# nothing here starts it, and no-one who never opens Settings > Channels
# ever has this process running or its dependencies installed at all.
cat > /etc/systemd/system/sudo-whatsapp-bridge.service << 'EOF'
[Unit]
Description=Sudo WhatsApp Bridge
After=network-online.target sudo-dashboard.service
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=/opt/whatsapp-bridge
ExecStart=/usr/bin/node /opt/whatsapp-bridge/bridge.js
Restart=always
RestartSec=5
User=root
NoNewPrivileges=true
ProtectSystem=full
ProtectHome=true
PrivateTmp=true
ReadWritePaths=-/opt/sudo/whatsapp-auth -/opt/sudo/whatsapp /var/lib /var/log
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF
# No enable/disable call here on purpose: writing this file does not start
# or enable anything by itself, and a re-run of this script -- dev-reset,
# repair, factory-retest -- must not silently turn off a bridge someone
# already paired. install-whatsapp-bridge.sh is the only thing that ever
# calls `systemctl enable` on this unit; whoever never ran that never has
# it running, and whoever did keeps it running across a reset.

# Check-ins ("Speak up on its own") are OpenClaw's own heartbeat, switched by
# checkins_enabled in config.json (on unless the owner turns it off) and set
# up by configure-openclaw.sh. Nothing to install here.

# ── Memory housekeeping (keep the agent's notes from silting up) ────────────
# Runs daily. No model call: it rotates old daily notes to memory/archive/ and
# flags MEMORY.md when it has outgrown a healthy size. The agent does the
# judgement-heavy distillation; this just keeps the mechanical parts tidy so
# search stays fast and the prompt stays small over months of use.
cat > /etc/systemd/system/sudo-curate.service << 'EOF'
[Unit]
Description=Sudo Memory Housekeeping
After=network-online.target sudo-dashboard.service
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=/usr/local/bin/sudo-curate.sh
User=root
NoNewPrivileges=true
ProtectSystem=full
ProtectHome=true
PrivateTmp=true
ReadWritePaths=/opt/sudo /var/log
StandardOutput=journal
StandardError=journal
EOF

cat > /etc/systemd/system/sudo-curate.timer << 'EOF'
[Unit]
Description=Sudo Memory Housekeeping Timer

[Timer]
OnBootSec=20min
OnUnitActiveSec=24h

[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload 2>/dev/null || true
systemctl enable --now sudo-curate.timer 2>/dev/null || true

# Automatic updates: on unless the owner has switched them off in Settings.
/usr/local/bin/sudo-autoupdate.sh default 2>/dev/null || true
# Helpers were just installed under their sudo-* names; nothing to redo
# (see finish_first_update in server.py).
mkdir -p /var/lib && touch /var/lib/sudo-helpers-renamed

# ── Sudo Dashboard (LAN + remote tunnel both use :80) ───────────────────────
cat > /etc/systemd/system/sudo-dashboard.service << 'EOF'
[Unit]
Description=Sudo Dashboard
After=network-online.target NetworkManager.service
Wants=network-online.target
ConditionPathExists=/var/lib/wifi-setup-configured

[Service]
Type=simple
ExecStartPre=/usr/local/bin/sudo-device-secrets.sh
ExecStart=/usr/bin/python3 /opt/sudo-dashboard/server.py
Restart=always
RestartSec=3
User=root
NoNewPrivileges=true
ProtectSystem=full
ProtectHome=true
PrivateTmp=true
ReadWritePaths=/opt/sudo /etc/sudo /var/lib /var/log /opt/sudo-dashboard

[Install]
WantedBy=multi-user.target
EOF

# ── Remote access (Cloudflare Quick Tunnel — no domain) ─────────────────────
cat > /etc/systemd/system/sudo-remote-access.service << 'EOF'
[Unit]
Description=Sudo Remote Access (Cloudflare Quick Tunnel)
After=network-online.target sudo-dashboard.service
Wants=network-online.target
ConditionPathExists=/var/lib/sudo-remote-enabled

[Service]
Type=simple
ExecStart=/usr/local/bin/sudo-remote-access.sh run
Restart=on-failure
RestartSec=10
User=root

[Install]
WantedBy=multi-user.target
EOF

# ── Cloud registration (opt-in; only when SUDO_BILLING=1) ────────
cat > /etc/systemd/system/sudo-cloud-init.service << 'EOF'
[Unit]
Description=Sudo Cloud Registration
After=network-online.target sudo-dashboard.service
Wants=network-online.target
ConditionPathExists=/var/lib/wifi-setup-configured
ConditionPathExists=!/var/lib/sudo-cloud-registered

[Service]
Type=oneshot
ExecStartPre=/bin/sleep 15
ExecStart=/usr/local/bin/sudo-cloud-init.sh
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
EOF

# ── Hotspot service (only before first WiFi config) ──────────────────────────
cat > /etc/systemd/system/raspi-hotspot.service << 'EOF'
[Unit]
Description=Sudo Setup Hotspot
After=NetworkManager.service wifi-setup.service
Wants=NetworkManager.service wifi-setup.service
ConditionPathExists=!/var/lib/wifi-setup-configured

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/local/bin/start-hotspot.sh
Restart=on-failure
RestartSec=15

[Install]
WantedBy=multi-user.target
EOF

cat > /usr/local/bin/start-hotspot.sh << 'HOTSPOT'
#!/bin/bash
LOG=/var/log/raspi-hotspot.log
# Mirrored onto the FAT boot partition: when the hotspot fails there is by
# definition no network to log in over, and /var/log is on ext4 which a
# Windows host cannot read. Truncated each boot so it stays small and always
# describes the run you just did.
BOOTLOG=/boot/firmware/hotspot.log
# Deliberately NOT piped through tee. A pipe here is dangerous: if tee cannot
# write the FAT partition it exits, stdout becomes a broken pipe, and the next
# echo kills this script by SIGPIPE -- leaving the AP up but never reaching the
# lines below that hand out DHCP. Write to one plain file, copy it on the way
# out, and nothing in the hotspot path depends on the copy succeeding.
exec >> "$LOG" 2>&1
trap 'tail -c 20000 "$LOG" > "$BOOTLOG" 2>/dev/null || true' EXIT
echo "=== hotspot start $(date) ==="
echo "regdomain: $(iw reg get 2>/dev/null | grep -m1 country || echo unknown)"

AP_IP="192.168.4.1"
SSID="Sudo Setup"
# No password: the setup network is open. See start_ap below.

if [ -f /var/lib/wifi-setup-configured ]; then
    echo "WiFi already configured — hotspot disabled by design"
    exit 0
fi

rfkill unblock wifi 2>/dev/null || true
for f in /var/lib/systemd/rfkill/*:wlan*; do
    [ -e "$f" ] && echo 0 > "$f" 2>/dev/null || true
done
REGDOM="$(sed -n 's/.*cfg80211\.ieee80211_regdom=\([A-Z][A-Z]\).*/\1/p' /boot/firmware/cmdline.txt 2>/dev/null)"
raspi-config nonint do_wifi_country "${REGDOM:-US}" 2>/dev/null || true

# Wait for NetworkManager + wlan0 (up to 90s)
for i in $(seq 1 45); do
    if nmcli general status >/dev/null 2>&1 && \
       nmcli -t -f DEVICE,TYPE dev 2>/dev/null | grep -q "^wlan0:wifi$"; then
        break
    fi
    sleep 2
done

# Drop any existing WiFi connection so AP can start
for con in $(nmcli -t -f NAME,TYPE con show --active 2>/dev/null | awk -F: '$2=="wifi"{print $1}'); do
    nmcli connection down "$con" 2>/dev/null || true
done

nmcli radio wifi on 2>/dev/null || true
nmcli device set wlan0 managed yes 2>/dev/null || true
nmcli connection down "$SSID" 2>/dev/null || true
nmcli connection delete "$SSID" 2>/dev/null || true
# Devices set up before the rename still carry the old profile; remove it so it never lingers.
nmcli connection down "RaspiSetup" 2>/dev/null || true
nmcli connection delete "RaspiSetup" 2>/dev/null || true
# A network typed into Raspberry Pi Imager is not the owner's choice: Sudo
# always starts at Sudo Setup. cloud-init turns it into a netplan profile
# named netplan-wlan0-<ssid>; until setup is done, forget every such profile
# (deleting through nmcli also removes its /etc/netplan file).
for uuid in $(nmcli -t -f UUID,TYPE,NAME con show 2>/dev/null | awk -F: '$2=="802-11-wireless" && $3 ~ /^netplan-/ {print $1}'); do
    echo "forgetting Imager Wi-Fi profile $uuid"
    nmcli connection delete uuid "$uuid" 2>/dev/null || true
done

start_ap() {
    # Built by hand rather than through `nmcli device wifi hotspot`: that
    # helper always attaches WPA, inventing a password when none is given,
    # and this network is deliberately open. The profile was deleted just
    # above, so a fresh one carries no security settings at all.
    nmcli con add type wifi ifname wlan0 con-name "$SSID" autoconnect no ssid "$SSID" 2>&1
    nmcli con modify "$SSID" 802-11-wireless.mode ap
    nmcli con modify "$SSID" 802-11-wireless.band bg
    nmcli con modify "$SSID" 802-11-wireless.channel 6
    # Defensive: strip security in case an older secured profile survived.
    nmcli con modify "$SSID" remove wifi-sec 2>/dev/null || true
    nmcli con modify "$SSID" ipv4.method shared
    nmcli con modify "$SSID" ipv4.addresses "${AP_IP}/24"
    if nmcli con up "$SSID" 2>&1; then
        return 0
    fi
    echo "open AP on channel 6 failed — retrying with an automatic channel"
    nmcli con modify "$SSID" 802-11-wireless.channel 0 2>/dev/null || true
    nmcli con up "$SSID" 2>&1
}

start_ap

# No security pinning here any more: the setup network is open, and the old
# wpa-psk/rsn/ccmp/pmf line would have put WPA straight back on.
# Pin band and channel. Left to choose, NetworkManager can land the AP on
# channel 12 or 13 — legal under regulatory domains like SA, but plenty of
# phones (US-market iPhones especially) will list such a network and then
# refuse to associate with it. The choice is made per boot, so it shows up as
# a hotspot that works one day and "cannot join" the next. 6 is safe anywhere.
nmcli connection modify "$SSID" 802-11-wireless.band bg 2>/dev/null || true
nmcli connection modify "$SSID" 802-11-wireless.channel 6 2>/dev/null || true
nmcli connection modify "$SSID" ipv4.addresses "${AP_IP}/24" 2>/dev/null || true
nmcli connection modify "$SSID" ipv4.method shared 2>/dev/null || true
nmcli connection down "$SSID" 2>/dev/null || true
nmcli connection up "$SSID" 2>/dev/null || true

sleep 4
if ip addr show wlan0 2>/dev/null | grep -q "${AP_IP}"; then
    echo "Hotspot active at ${AP_IP}"
    # Record the channel actually in use — if a phone still cannot join, this
    # is the first thing worth knowing.
    iw dev wlan0 info 2>/dev/null | grep -E "channel|ssid|type" | sed 's/^/  /' || true

    # A phone that associates but gets no address reports it the same way as
    # one that could not associate at all: "unable to join". These lines
    # separate the two cases. `shared` is what makes NetworkManager run
    # dnsmasq for DHCP and DNS; if that failed to start, nothing here hands
    # the phone an address and the AP looks fine from this side regardless.
    echo "DHCP/DNS check:"
    pgrep -a dnsmasq | sed 's/^/  /' || echo "  dnsmasq NOT running — no DHCP will be offered"
    ss -ulnp 2>/dev/null | grep -E ":67|:53" | sed 's/^/  /' || echo "  nothing listening on DHCP/DNS ports"
    nmcli -g ipv4.method,ipv4.addresses connection show "$SSID" 2>/dev/null | sed 's/^/  ipv4: /' || true
    echo "security (empty means open):"
    nmcli -g 802-11-wireless-security.key-mgmt connection show "$SSID" 2>/dev/null | sed 's/^/  key-mgmt: /' || true
    echo "recent NetworkManager entries:"
    journalctl -u NetworkManager --no-pager -n 25 2>/dev/null | sed 's/^/  /' || true
    ip addr show wlan0
    exit 0
fi

echo "Hotspot failed — diagnostics:"
nmcli dev status || true
nmcli radio || true
nmcli -f GENERAL,WIFI-PROPERTIES device show wlan0 2>/dev/null || true
iw dev wlan0 info 2>/dev/null || true
iw reg get 2>/dev/null | head -5 || true
rfkill list 2>/dev/null || true
ip addr show wlan0 || true
journalctl -u NetworkManager --no-pager -n 40 2>/dev/null || true
exit 1
HOTSPOT
chmod +x /usr/local/bin/start-hotspot.sh

# ── mDNS — reach device as http://raspberrypi.local ─────────────────────────
# Enable only -- installing is impossible here. This runs during first boot,
# before the hotspot exists, so there is no network and apt cannot reach a
# mirror. If the package is absent, the portal installs it right after the
# Wi-Fi join instead (ensure_mdns in wifi-setup/app.py), which is the first
# moment the device is actually online.
if systemctl list-unit-files avahi-daemon.service 2>/dev/null | grep -q avahi-daemon; then
    systemctl enable avahi-daemon.service 2>/dev/null || true
    systemctl start avahi-daemon.service 2>/dev/null || true
else
    echo "avahi-daemon not installed — .local will be set up after Wi-Fi join"
fi

# ── Remove legacy services ───────────────────────────────────────────────────
systemctl disable captive-portal.service iptables-restore.service iptables-save.service 2>/dev/null || true
systemctl stop captive-portal.service 2>/dev/null || true
rm -f /etc/systemd/system/captive-portal.service
rm -f /etc/systemd/system/iptables-restore.service
rm -f /etc/systemd/system/iptables-save.service
rm -f /usr/local/bin/captive-portal.sh

# ── Keep the system log across restarts ────────────────────────────────────
# Raspberry Pi OS keeps it in memory only, so after a crash or a power cut
# there is no record of what happened (a demo Pi dropped off the network on
# 2026-11-15 and nothing could say why). Capped so it never fills the card.
mkdir -p /etc/systemd/journald.conf.d
if [ ! -f /etc/systemd/journald.conf.d/80-sudo-persistent.conf ]; then
  printf '[Journal]\nStorage=persistent\nSystemMaxUse=200M\n' \
    > /etc/systemd/journald.conf.d/80-sudo-persistent.conf
  systemctl restart systemd-journald 2>/dev/null || true
fi

# ── apt: accept a repository renaming itself ────────────────────────────────
# Debian relabelled trixie-security (Label/Codename) in Nov 2026, and apt
# refuses to update past such a change until told to accept it. Every install
# that runs apt-get update then failed -- Tailscale's installer first of all.
# Origin is left out on purpose: a repository changing who it is should still
# stop apt. Signatures are checked as before.
mkdir -p /etc/apt/apt.conf.d
cat > /etc/apt/apt.conf.d/80sudo-releaseinfo << 'EOF'
Acquire::AllowReleaseInfoChange::Label "true";
Acquire::AllowReleaseInfoChange::Codename "true";
Acquire::AllowReleaseInfoChange::Suite "true";
Acquire::AllowReleaseInfoChange::Version "true";
EOF

# ── The Pi's own password: random, and this device's alone ─────────────────
# Imager wrote the account, with whatever password it was given -- the same on
# every card flashed with the same settings. Replace it with a random one the
# owner can see and change in Settings > This device > Pi password. Runs while
# no password is saved: this first boot, and the first boot after Reset setup
# (which clears it). The account can appear after this script has run, so the
# helper waits for it.
cat > /etc/systemd/system/sudo-first-password.service << 'EOF'
[Unit]
Description=Give the Pi's account a random password of its own
After=cloud-init.target
ConditionPathExists=!/etc/sudo/ssh_password

[Service]
Type=oneshot
ExecStart=/usr/local/bin/sudo-first-password.sh
TimeoutStartSec=700

[Install]
WantedBy=multi-user.target
EOF
systemctl enable sudo-first-password.service 2>/dev/null || true

# ── Dev SSH access (only when prepare-sd.sh --dev staged a key) ─────────────
if [ -f "${BOOT}/dev-authorized_keys" ]; then
    DEV_USER="$(getent passwd 1000 | cut -d: -f1)"
    DEV_HOME="$(getent passwd 1000 | cut -d: -f6)"
    if [ -n "$DEV_USER" ] && [ -d "$DEV_HOME" ]; then
        mkdir -p "${DEV_HOME}/.ssh"
        cat "${BOOT}/dev-authorized_keys" >> "${DEV_HOME}/.ssh/authorized_keys"
        # Drop duplicates if this ran before
        sort -u "${DEV_HOME}/.ssh/authorized_keys" -o "${DEV_HOME}/.ssh/authorized_keys"
        chmod 700 "${DEV_HOME}/.ssh"
        chmod 600 "${DEV_HOME}/.ssh/authorized_keys"
        chown -R "${DEV_USER}:${DEV_USER}" "${DEV_HOME}/.ssh"

        # Key is installed, so passwords are no longer needed to get in.
        mkdir -p /etc/ssh/sshd_config.d
        cat > /etc/ssh/sshd_config.d/10-sudo-dev.conf << 'EOF'
PasswordAuthentication no
PermitRootLogin no
EOF
        echo "Dev SSH: key installed for ${DEV_USER}, password login disabled"
    else
        # On a fresh Imager card the user is created by cloud-init, which runs
        # after this. Keep the key and install it once the user exists.
        mkdir -p /etc/sudo
        install -m 600 "${BOOT}/dev-authorized_keys" /etc/sudo/dev-authorized_keys
        cat > /usr/local/bin/sudo-dev-key.sh << 'DEVKEY'
#!/bin/bash
for i in $(seq 1 120); do
  DEV_USER="$(getent passwd 1000 | cut -d: -f1)"
  DEV_HOME="$(getent passwd 1000 | cut -d: -f6)"
  [ -n "$DEV_USER" ] && [ -d "$DEV_HOME" ] && break
  sleep 5
done
[ -n "$DEV_USER" ] && [ -d "$DEV_HOME" ] || exit 1
mkdir -p "$DEV_HOME/.ssh"
cat /etc/sudo/dev-authorized_keys >> "$DEV_HOME/.ssh/authorized_keys"
sort -u "$DEV_HOME/.ssh/authorized_keys" -o "$DEV_HOME/.ssh/authorized_keys"
chmod 700 "$DEV_HOME/.ssh"; chmod 600 "$DEV_HOME/.ssh/authorized_keys"
chown -R "$DEV_USER:$DEV_USER" "$DEV_HOME/.ssh"
printf 'PasswordAuthentication no\nPermitRootLogin no\n' > /etc/ssh/sshd_config.d/10-sudo-dev.conf
systemctl reload ssh 2>/dev/null || true
rm -f /etc/sudo/dev-authorized_keys
systemctl disable sudo-dev-key.service 2>/dev/null || true
echo "Dev SSH: key installed for $DEV_USER" >> /boot/firmware/firstrun.log
DEVKEY
        chmod +x /usr/local/bin/sudo-dev-key.sh
        cat > /etc/systemd/system/sudo-dev-key.service << 'EOF'
[Unit]
Description=Install the dev SSH key once the first user exists
After=cloud-init.target

[Service]
Type=oneshot
ExecStart=/usr/local/bin/sudo-dev-key.sh
TimeoutStartSec=700

[Install]
WantedBy=multi-user.target
EOF
        systemctl enable sudo-dev-key.service 2>/dev/null || true
        echo "Dev SSH: no uid-1000 user yet — key will be installed once it exists"
    fi
    systemctl enable ssh 2>/dev/null || true
    systemctl start ssh 2>/dev/null || true
    rm -f "${BOOT}/dev-authorized_keys"
fi


# ── Recovery: reopen setup if the saved Wi-Fi is gone ───────────────────────
# Once configured, the hotspot and portal are disabled by design. That is
# right at home and wrong everywhere else: carry the device to a new place,
# or change the router password, and it comes up with no way in and no way to
# tell it the new network. Reflashing to move a box between rooms is not a
# product.
#
# This watches for a usable address after boot. If none appears it clears the
# configured marker and starts the hotspot and portal, so Sudo Setup shows up
# again in Wi-Fi settings exactly like a new device. Reconnecting rewrites the
# marker and the device returns to normal on its own.
cat > /usr/local/bin/sudo-netwatch.sh << 'NETWATCH'
#!/bin/bash
LOG=/var/log/sudo-netwatch.log
BOOTLOG=/boot/firmware/netwatch.log
exec >> "$LOG" 2>&1
trap 'tail -c 8000 "$LOG" > "$BOOTLOG" 2>/dev/null || true' EXIT
echo "=== netwatch $(date) ==="

MARKER=/var/lib/wifi-setup-configured
GRACE=${SUDO_NETWATCH_GRACE:-120}

if [ ! -f "$MARKER" ]; then
    echo "not configured yet — the first-run flow owns the hotspot"
    exit 0
fi

# Any global IPv4 that is not the AP's own address counts, so a device on
# ethernet is left alone: it is reachable, just not over Wi-Fi.
have_network() {
    local addrs a
    addrs="$(ip -4 -o addr show scope global 2>/dev/null | awk '$2 != "lo" {print $4}' | cut -d/ -f1)"
    for a in $addrs; do
        [ "$a" = "192.168.4.1" ] && continue
        echo "  address: $a"
        return 0
    done
    return 1
}

waited=0
while [ "$waited" -lt "$GRACE" ]; do
    if have_network; then
        echo "network up after ${waited}s — nothing to do"
        exit 0
    fi
    sleep 2
    waited=$((waited + 2))
done

echo "no usable address after ${GRACE}s — reopening setup"
# Clearing the marker is what flips the ConditionPathExists on both units.
rm -f "$MARKER"
# That only helps for this boot. A configured device has these two units
# disabled (install-factory.sh and finalize_setup both turn them off), so
# without enabling them here the next reboot starts nothing: the marker is
# gone, the hotspot is not enabled and the dashboard is conditioned out --
# no network, no hotspot, no dashboard. finalize_setup disables them again
# once the owner has joined a network.
systemctl enable raspi-hotspot.service wifi-setup.service 2>&1 || true
# The dashboard is already holding port 80 from this boot, and the portal
# wants the same port. Stop it first or the portal cannot bind and the
# hotspot appears with nothing serving it.
systemctl stop sudo-dashboard.service 2>&1 || true
systemctl start raspi-hotspot.service 2>&1 || true
systemctl start wifi-setup.service 2>&1 || true
systemctl is-active wifi-setup.service | sed 's/^/  portal: /' || true
sleep 5
ip addr show wlan0 2>/dev/null | grep -q "192.168.4.1" \
    && echo "Sudo Setup is back at 192.168.4.1" \
    || echo "hotspot did not come up — see /boot/firmware/hotspot.log"
NETWATCH
chmod +x /usr/local/bin/sudo-netwatch.sh

cat > /etc/systemd/system/sudo-netwatch.service << 'EOF'
[Unit]
Description=Sudo network watchdog — reopen setup if the saved Wi-Fi is unreachable
After=NetworkManager.service network.target
Wants=NetworkManager.service

[Service]
Type=oneshot
RemainAfterExit=no
ExecStart=/usr/local/bin/sudo-netwatch.sh
TimeoutStartSec=400

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload

# ── On-device greeter ───────────────────────────────────────────────────────
# Runs on boot rather than from the portal: the portal reboots seconds after a
# successful join, which would kill a multi-minute download halfway. This
# runs each boot (and from the retry timer) and exits immediately once the
# model is in place, so a device that was offline picks it up on its own.
cat > /etc/systemd/system/sudo-local-model.service << 'EOF'
[Unit]
Description=Install the on-device greeter model
After=network-online.target NetworkManager.service
Wants=network-online.target
ConditionPathExists=/var/lib/wifi-setup-configured

[Service]
# exec, not oneshot: boot does not wait for it, and there is no time limit
# for a slow line to hit. configure-agent.sh adds the retry timer.
Type=exec
ExecStart=/usr/local/bin/sudo-install-local-model.sh
# systemd units get no HOME, and the ollama CLI panics without one.
Environment=HOME=/root
# Nothing depends on this: the box works without it, chat just falls back.
SuccessExitStatus=0 1

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload

# Raspberry Pi Imager's Wi-Fi reaches the device through cloud-init's
# network config. Sudo picks the network itself (Sudo Setup), so cloud-init
# must not write one, now or on a later boot.
mkdir -p /etc/cloud/cloud.cfg.d
printf 'network: {config: disabled}
' > /etc/cloud/cloud.cfg.d/99-sudo-network.cfg

# Enable based on setup state
if [ -f /var/lib/wifi-setup-configured ]; then
    systemctl enable sudo-dashboard.service sudo-remote-access.service
    # Cloud registration only if this build opted into Sudo credits.
    if [ "${BILLING_ON}" = "1" ]; then
        systemctl enable sudo-cloud-init.service
    else
        systemctl disable sudo-cloud-init.service 2>/dev/null || true
    fi
    systemctl disable wifi-setup.service raspi-hotspot.service 2>/dev/null || true
else
    systemctl enable wifi-setup.service raspi-hotspot.service
    systemctl disable sudo-dashboard.service sudo-cloud-init.service sudo-remote-access.service 2>/dev/null || true
fi

# Always on: it is the only thing that can recover a device whose saved
# network has gone away, and it is a no-op before first setup.
# Not on machines installed by install.sh: they are set up on a network that
# is theirs to manage, often without a radio that can host a hotspot, and
# reopening setup there would switch the dashboard off.
if [ "$INSTALL_KIND" = "linux" ]; then
    systemctl disable sudo-netwatch.service 2>/dev/null || true
else
    systemctl enable sudo-netwatch.service 2>/dev/null || true
fi
systemctl enable sudo-local-model.service 2>/dev/null || true

# Sudo credit: a card Sudo flashed carries a one-time code worth the $5
# start (prepare-sd.sh asks the credit service for it). It leaves the boot
# partition, which anyone with the card can read, for a root-only file. A code
# already moved is never overwritten, so a repair flash cannot add a second.
if [ -f "${BOOT}/sudo-credit-code" ]; then
    mkdir -p /etc/sudo
    CODE="$(tr -cd 'A-Za-z0-9-' < "${BOOT}/sudo-credit-code" | head -c 40)"
    if [ -n "$CODE" ]; then
        SUDO_CREDIT_CODE="$CODE" python3 - << 'PYCREDIT'
import json, os
path = "/etc/sudo/credit.json"
try:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
except Exception:
    data = {}
if not data.get("started") and not data.get("claim_code"):
    data["claim_code"] = os.environ["SUDO_CREDIT_CODE"]
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
PYCREDIT
    fi
    rm -f "${BOOT}/sudo-credit-code"
fi

echo "=== install-factory complete ==="
echo "Dashboard credentials: /etc/sudo/dashboard_credentials.txt"
echo "Remote link: enabled from onboarding (no domain needed)"
