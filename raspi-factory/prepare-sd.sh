#!/bin/bash
# prepare-sd.sh — copy factory bundle to SD card boot partition (macOS / Linux)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
FIRSTRUN="$SCRIPT_DIR/firstrun.sh"
REPAIR="$SCRIPT_DIR/repair-portal.sh"
RESET="$SCRIPT_DIR/factory-reset.sh"
RETEST="$SCRIPT_DIR/factory-retest.sh"
DEVRESET="$SCRIPT_DIR/dev-reset.sh"
INSTALL="$SCRIPT_DIR/install-factory.sh"
WIFI_SETUP="$SCRIPT_DIR/wifi-setup"
SUDO_DASH="$SCRIPT_DIR/sudo-dashboard"
SUDO_PI="$SCRIPT_DIR/sudo-pi"
WHATSAPP_BRIDGE="$SCRIPT_DIR/whatsapp-bridge"
SUDO_API="$SCRIPT_DIR/sudo-api"
OPENCLAW_SRC="$SCRIPT_DIR/openclaw"
CLOUDFLARED="$SCRIPT_DIR/cloudflared"
DOWNLOAD_CF="$SCRIPT_DIR/scripts/download-cloudflared.sh"

MODE="install"
BOOT=""
DEV=0
DEV_KEYS="$SCRIPT_DIR/dev/authorized_keys"

usage() {
    cat <<EOF
Usage: $0 [--repair | --reset | --retest] [BOOT_VOLUME_PATH]

  (default)     First-time factory install (firstrun.sh on next boot)
  --repair      Upgrade bundle — keeps WiFi + existing setup state
  --reset       Wipe WiFi config and bring Sudo Setup hotspot back
  --retest      Soft reset for full UX test — KEEPS WiFi, clears onboarding/remote
  --devreset    Repeat the new-user run WITHOUT losing your setup. Wipes WiFi
                and onboarding like --reset, but keeps SSH, your API keys,
                ability toggles and Claude Code. Use this for repeat testing.

  --forget-keys With --devreset, ALSO clear saved API keys, so the device
                comes up with no key at all. Without it keys are kept.

  --import FILE Move an existing OpenClaw agent into this Sudo on first boot.
                FILE comes from scripts/make-openclaw-import.py. It holds the
                agent's keys and WhatsApp login; the device deletes it from
                the card once the agent has moved in.

  --dev         ALSO enable SSH on this card (in-house units only).
                Combine with any mode: $0 --repair --dev
                Put your public key at dev/authorized_keys first and it is
                installed for key-only login. NEVER use on a customer unit.

Examples:
  $0                  # fresh flash
  $0 --reset          # hotspot missing because WiFi was already configured
  $0 --repair
  $0 --retest          # test onboarding again without redoing WiFi
EOF
}

find_boot_volume() {
    local vol
    for vol in /Volumes/bootfs /Volumes/boot /Volumes/BOOT; do
        if [ -d "$vol" ] && [ -f "$vol/cmdline.txt" ]; then
            echo "$vol"
            return 0
        fi
    done
    # macOS renames colliding volumes to "bootfs 1", "bootfs 2", …
    shopt -s nullglob 2>/dev/null || true
    for vol in /Volumes/bootfs*; do
        if [ -d "$vol" ] && [ -f "$vol/cmdline.txt" ]; then
            echo "$vol"
            return 0
        fi
    done
    return 1
}

# Refuse to overlay a card that cannot boot Linux (constant LED blink / no hotspot).
assert_boot_firmware() {
    local boot="$1"
    local missing=()
    local f

    for f in start.elf start4.elf kernel8.img cmdline.txt; do
        if [ ! -f "$boot/$f" ] || [ ! -s "$boot/$f" ]; then
            missing+=("$f")
        fi
    done

    # config.txt must be real text, not a null-filled / FSCK-damaged blob
    if [ ! -f "$boot/config.txt" ]; then
        missing+=("config.txt")
    elif ! grep -qE '^[#[:space:]]*[a-zA-Z]' "$boot/config.txt" 2>/dev/null; then
        missing+=("config.txt(corrupt)")
    fi

    # Tiny initramfs files are a common FSCK failure mode on this card
    if [ -f "$boot/initramfs_2712" ]; then
        local isize
        isize="$(wc -c < "$boot/initramfs_2712" | tr -d ' ')"
        if [ "$isize" -lt 100000 ]; then
            missing+=("initramfs_2712(corrupt:${isize}B)")
        fi
    fi

    if [ ${#missing[@]} -gt 0 ]; then
        echo "ERROR: Boot partition is missing/corrupt firmware: ${missing[*]}"
        echo ""
        echo "Constant LED blink + no hotspot/WiFi usually means the FAT boot"
        echo "partition cannot load the GPU firmware / kernel — NOT a WiFi bug."
        echo ""
        echo "Fix: restore boot firmware, then re-run this script:"
        echo "  ./repair-boot-firmware.sh \"$boot\""
        echo "  $0 --reset \"$boot\""
        echo ""
        echo "Or re-flash Raspberry Pi OS with Imager, then:"
        echo "  $0 /Volumes/bootfs"
        exit 1
    fi
}

cleanup_leftovers() {
    local boot="$1"
    if [ -d "$boot/{wifi-setup" ]; then
        rm -rf "$boot/{wifi-setup"
        echo "Removed leftover broken folder: {wifi-setup"
    fi
    rm -f "$boot/install-wifi-setup.sh" 2>/dev/null || true
    find "$boot" -maxdepth 3 -name '.DS_Store' -delete 2>/dev/null || true
    find "$boot" -maxdepth 3 -name '._*' -delete 2>/dev/null || true
}

# Raspberry Pi Imager can write a Wi-Fi network into network-config. Sudo
# ignores it and always starts at Sudo Setup, so take it off the card before
# cloud-init can use it (ethernet settings stay).
strip_imager_wifi() {
    local f="$1/network-config"
    [ -f "$f" ] || return 0
    grep -q '^[[:space:]]*wifis:' "$f" || return 0
    awk '
        /^[[:space:]]*wifis:/ { skip = 1; ind = match($0, /[^ ]/); next }
        skip && /^[[:space:]]*$/ { next }
        skip { if (match($0, /[^ ]/) > ind) next; skip = 0 }
        { print }
    ' "$f" > "$f.tmp" && mv "$f.tmp" "$f"
    echo "Imager Wi-Fi removed from network-config: Sudo always starts at Sudo Setup"
}

patch_cmdline() {
    local boot="$1"
    local script_name="$2"
    local cmdline="$boot/cmdline.txt"

    if [ ! -f "$cmdline" ]; then
        echo "ERROR: cmdline.txt not found at $cmdline"
        exit 1
    fi

    local content root_part
    content="$(tr -d '\n' < "$cmdline")"
    # Preserve this card's root=PARTUUID=… (never inherit one from a donor image)
    root_part="$(printf '%s' "$content" | grep -oE 'root=PARTUUID=[^ ]+' | head -1 || true)"
    content="$(printf '%s' "$content" | sed -E \
        's/ systemd\.run=[^ ]*//g; s/ systemd\.run_success_action=[^ ]*//g; s/ systemd\.unit=[^ ]*//g')"
    if [ -n "$root_part" ] && ! printf '%s' "$content" | grep -q 'root=PARTUUID='; then
        content="$(printf '%s' "$content" | sed -E "s|root=[^ ]+|${root_part}|")"
    fi
    printf '%s systemd.run=/boot/firmware/%s systemd.run_success_action=reboot systemd.unit=kernel-command-line.target\n' \
        "$content" "$script_name" > "$cmdline"
    echo "cmdline.txt patched → will run ${script_name} on next boot"
    if [ -n "$root_part" ]; then
        echo "Kept $root_part"
    fi
}

warn_old_os() {
    # issue.txt: "Raspberry Pi reference 2026-10-06". Older images have been
    # seen to raise a setup hotspot that current phones cannot join.
    local d
    d="$(sed -n 's/^Raspberry Pi reference \([0-9-]*\).*/\1/p' "$1/issue.txt" 2>/dev/null | head -1)"
    [ -n "$d" ] || return 0
    if [ "${d:0:4}" -lt 2025 ] 2>/dev/null; then
        echo ""
        echo "WARNING: this card has Raspberry Pi OS from $d."
        echo "  Phones may not be able to join the setup hotspot on images that old."
        echo "  Flash the current Raspberry Pi OS (64-bit) with Raspberry Pi Imager first."
        echo ""
    fi
}

copy_factory_files() {
    local boot="$1"

    if [ ! -f "$CLOUDFLARED/cloudflared" ]; then
        echo "cloudflared binary missing — downloading..."
        bash "$DOWNLOAD_CF"
    fi

    # picoclaw/ is from older cards; nothing reads it now.
    rm -rf "$boot/wifi-setup" "$boot/sudo-dashboard" "$boot/sudo-pi" "$boot/sudo-api" "$boot/picoclaw" "$boot/openclaw" "$boot/cloudflared" "$boot/whatsapp-bridge"
    mkdir -p "$boot/wifi-setup/templates" "$boot/sudo-dashboard" "$boot/sudo-pi" "$boot/sudo-api" "$boot/openclaw" "$boot/cloudflared" "$boot/whatsapp-bridge"

    cp "$WIFI_SETUP/app.py" "$boot/wifi-setup/"
    cp "$WIFI_SETUP/templates/"*.html "$boot/wifi-setup/templates/"
    cp "$WIFI_SETUP/templates/brand.css" "$boot/wifi-setup/templates/"
    mkdir -p "$boot/wifi-setup/assets/fonts"
    cp "$WIFI_SETUP/assets/"*.css "$boot/wifi-setup/assets/"
    cp "$WIFI_SETUP/assets/sudo-wordmark.svg" "$boot/wifi-setup/assets/"
    cp "$WIFI_SETUP/assets/fonts/"*.woff2 "$boot/wifi-setup/assets/fonts/"

    cp "$SUDO_DASH/index.html" "$boot/sudo-dashboard/"
    cp "$SUDO_DASH/"*.py "$boot/sudo-dashboard/"
    cp "$SUDO_DASH/app.css" "$boot/sudo-dashboard/"
    cp "$SUDO_DASH/i18n.js" "$boot/sudo-dashboard/"
    cp "$SUDO_DASH/manifest.json" "$boot/sudo-dashboard/"
    cp "$SUDO_DASH/"*.svg "$boot/sudo-dashboard/"
    cp "$SUDO_DASH/"*.png "$boot/sudo-dashboard/"

    # OpenClaw's base settings, Sudo's model list, the agent's workspace
    # templates (SOUL/IDENTITY/USER/AGENTS/HEARTBEAT/PENDING) and Sudo's plugins.
    cp "$OPENCLAW_SRC/openclaw.base.json" "$OPENCLAW_SRC/models.json" "$boot/openclaw/"
    cp -r "$OPENCLAW_SRC/workspace" "$boot/openclaw/"
    cp -r "$OPENCLAW_SRC/plugins" "$boot/openclaw/"
    # The apps every Sudo comes with (Book); install-factory.sh installs them.
    [ -d "$OPENCLAW_SRC/builtin-apps" ] && cp -r "$OPENCLAW_SRC/builtin-apps" "$boot/openclaw/"
    # The version this card carries. Without it the device reports 0.0.0 and
    # its first automatic update treats any release as newer.
    cp "$SCRIPT_DIR/VERSION" "$boot/sudo-version"
    # Prebuilt arm64 OpenClaw (~54MB). Without it the device installs from npm
    # on first boot, which works but takes longer and needs the registry up.
    if [ -f "$SCRIPT_DIR/openclaw/openclaw-bundle.tar.gz" ]; then
        cp "$SCRIPT_DIR/openclaw/openclaw-bundle.tar.gz" "$boot/openclaw/"
    fi
    cp "$CLOUDFLARED/cloudflared" "$boot/cloudflared/"

    cp "$SUDO_PI/"*.sh "$boot/sudo-pi/"
    # Same glob sudo-update.sh uses for helpers. Naming one .py here is how
    # spend-guard.py went missing: install-factory.sh expects it on the card.
    cp "$SUDO_PI/"*.py "$boot/sudo-pi/"
    # Helpers without an extension (the agent's screenshot tool).
    cp "$SUDO_PI/sudo-screenshot" "$boot/sudo-pi/"
    cp "$WHATSAPP_BRIDGE/package.json" "$boot/whatsapp-bridge/"
    cp "$WHATSAPP_BRIDGE/bridge.js" "$boot/whatsapp-bridge/"
    # Do NOT copy cloudflare.conf — Quick Tunnel needs no API token / domain
    rm -f "$boot/sudo-pi/cloudflare.conf" 2>/dev/null || true
    # Only for the optional Sudo-credits build; the public repo has no sudo-api/.
    [ -f "$SUDO_API/api.url.default" ] && cp "$SUDO_API/api.url.default" "$boot/sudo-api/"

    cp "$INSTALL" "$boot/install-factory.sh"
    chmod +x "$boot/install-factory.sh"
}

# Everything copied above runs on Linux. If the flashing machine's git has
# core.autocrlf=true (the Windows default), the scripts arrive with CRLF and
# bash reads the trailing CR as part of each command — "$BOOT/x" becomes
# "$BOOT\r/x", every path breaks, and install-factory.sh dies with a syntax
# error at EOF. The card looks perfect from the host while the device
# installs nothing. Strip CR here so this cannot depend on git config.
normalize_line_endings() {
    local boot="$1"
    local f fixed=0
    while IFS= read -r f; do
        if LC_ALL=C grep -qU $'\r' "$f" 2>/dev/null; then
            sed -i 's/\r$//' "$f" && fixed=$((fixed + 1))
        fi
    done < <(find "$boot" -maxdepth 3 -type f \( -name '*.sh' -o -name '*.py'              -o -name '*.html' -o -name '*.css' -o -name '*.json' -o -name '*.md' -o -name '*.js' \) 2>/dev/null)
    if [ "$fixed" -gt 0 ]; then
        echo "Normalised CRLF -> LF in $fixed script(s) on the card"
    fi
}

# SSH for in-house development only. Off unless --dev is passed, so a
# customer card never ships with a listening sshd.
apply_dev_access() {
    local boot="$1"

    if [ "$DEV" -ne 1 ]; then
        # Make sure a card reused from dev work doesn't keep SSH enabled.
        rm -f "$boot/ssh" "$boot/dev-authorized_keys" "$boot/dev-setup.sh" 2>/dev/null || true
        return 0
    fi

    # Raspberry Pi OS enables sshd on boot when this file exists, then removes it.
    : > "$boot/ssh"

    # Prefer an explicit dev/authorized_keys, otherwise just use the key this
    # machine already has. Nothing to generate or copy by hand in the common case.
    local key=""
    if [ -f "$DEV_KEYS" ] && [ -s "$DEV_KEYS" ]; then
        key="$DEV_KEYS"
        echo "DEV: SSH enabled, key-only login (dev/authorized_keys)"
    else
        local candidate
        for candidate in "$HOME/.ssh/id_ed25519.pub" "$HOME/.ssh/id_ecdsa.pub" "$HOME/.ssh/id_rsa.pub"; do
            if [ -f "$candidate" ] && [ -s "$candidate" ]; then
                key="$candidate"
                echo "DEV: SSH enabled, key-only login (using $(basename "$candidate"))"
                break
            fi
        done
    fi

    if [ -n "$key" ]; then
        cp "$key" "$boot/dev-authorized_keys"
    else
        echo "DEV: SSH enabled with PASSWORD login — no SSH key found on this machine."
        echo "     For key-only access, create one and re-run:"
        echo "       ssh-keygen -t ed25519"
    fi

    if [ -f "$SCRIPT_DIR/dev-setup.sh" ]; then
        cp "$SCRIPT_DIR/dev-setup.sh" "$boot/dev-setup.sh"
        chmod +x "$boot/dev-setup.sh"
    fi
}

# Sudo credit start code ($5), for cards Sudo itself flashes. Needs Sudo's
# admin key in ~/.sudo/credit-admin-key (or SUDO_CREDIT_ADMIN_KEY_FILE); it
# is never in the repo. One code per card, used once, only on a fresh install.
CREDIT_URL="https://gluklijoptuvampxmtbl.supabase.co/functions/v1/credit"
add_credit_code() {
    local boot="$1"
    local keyfile="${SUDO_CREDIT_ADMIN_KEY_FILE:-$HOME/.sudo/credit-admin-key}"
    rm -f "$boot/sudo-credit-code" 2>/dev/null || true
    [ "$MODE" = "install" ] || return 0
    [ -f "$keyfile" ] || { echo "No Sudo credit code (no admin key on this computer)."; return 0; }
    local out code
    out="$(curl -fsS -m 20 -X POST "$CREDIT_URL/admin/codes" \
        -H "x-sudo-admin-key: $(tr -d '\r\n' < "$keyfile")" -H "Content-Type: application/json" \
        -d "{\"count\":1,\"amount_usd\":5,\"note\":\"flashed $(date +%Y-%m-%d)\"}" 2>/dev/null)" || out=""
    code="$(printf '%s' "$out" | grep -o 'SUDO-[A-Z0-9-]*' | head -1)"
    if [ -n "$code" ]; then
        printf '%s\n' "$code" > "$boot/sudo-credit-code"
        echo "Sudo credit: \$5 start code added to this card."
    else
        echo "WARNING: could not get a Sudo credit code; this card starts with \$0 credit."
    fi
}

prepare_boot() {
    local boot="$1"

    echo "Using boot volume: $boot"
    echo "Mode: $MODE"

    assert_boot_firmware "$boot"
    warn_old_os "$boot"

    for f in "$INSTALL" "$WIFI_SETUP/app.py" "$SUDO_DASH/index.html" "$SUDO_DASH/server.py" "$SUDO_PI/device-secrets.sh" "$SUDO_PI/setup-remote-access.sh" \
             "$OPENCLAW_SRC/models.json" "$OPENCLAW_SRC/workspace/SOUL.md" "$OPENCLAW_SRC/workspace/AGENTS.md"; do
        if [ ! -f "$f" ]; then
            echo "ERROR: Missing required file: $f"
            exit 1
        fi
    done

    cleanup_leftovers "$boot"
    copy_factory_files "$boot"
    normalize_line_endings "$boot"
    apply_dev_access "$boot"
    add_credit_code "$boot"

    case "$MODE" in
        reset)
            cp "$RESET" "$boot/factory-reset.sh"
            chmod +x "$boot/factory-reset.sh"
            patch_cmdline "$boot" "factory-reset.sh"
            echo ""
            echo "Reset mode — will wipe WiFi config and restart Sudo Setup hotspot."
            ;;
        devreset)
            cp "$DEVRESET" "$boot/dev-reset.sh"
            chmod +x "$boot/dev-reset.sh"
            patch_cmdline "$boot" "dev-reset.sh"
            # A marker rather than a second script: dev-reset.sh reads it on
            # the device and clears the saved API keys, so the default stays
            # "keep my keys" and forgetting them is always something asked for.
            if [ "${FORGET_KEYS:-0}" = "1" ]; then
                : > "$boot/forget-keys"
                echo ""
                echo "Dev reset — SSH and Claude Code kept, API keys WILL be cleared."
            else
                rm -f "$boot/forget-keys" 2>/dev/null || true
                echo ""
                echo "Dev reset — full new-user run, but SSH / keys / Claude Code are kept."
            fi
            ;;
        retest)
            cp "$RETEST" "$boot/factory-retest.sh"
            chmod +x "$boot/factory-retest.sh"
            patch_cmdline "$boot" "factory-retest.sh"
            echo ""
            echo "Retest mode — keeps WiFi, clears onboarding / remote link / cloud marker."
            echo "After reboot: login → setup preferences → chat / billing / public link."
            ;;
        repair)
            cp "$REPAIR" "$boot/repair-portal.sh"
            chmod +x "$boot/repair-portal.sh"
            patch_cmdline "$boot" "repair-portal.sh"
            echo ""
            echo "Repair mode — upgrades bundle, keeps existing WiFi if configured."
            echo "Hotspot will NOT return if WiFi was already set up."
            echo "Use --reset instead to bring hotspot back."
            ;;
        install)
            cp "$FIRSTRUN" "$boot/firstrun.sh"
            chmod +x "$boot/firstrun.sh"
            patch_cmdline "$boot" "firstrun.sh"
            strip_imager_wifi "$boot"
            echo ""
            echo "Install mode — firstrun.sh runs on next boot."
            ;;
    esac

    echo ""
    echo "Eject SD → boot Pi → wait ~2 min"
    if [ "$MODE" = "reset" ] || [ "$MODE" = "install" ] || [ "$MODE" = "devreset" ]; then
        echo "Hotspot: Sudo Setup (open, no password) → http://192.168.4.1/"
    else
        echo "WiFi kept → http://raspberrypi.local"
    fi
}

while [ $# -gt 0 ]; do
    case "$1" in
        -h|--help) usage; exit 0 ;;
        --repair) MODE="repair"; shift ;;
        --reset)  MODE="reset"; shift ;;
        --retest) MODE="retest"; shift ;;
        --devreset) MODE="devreset"; shift ;;
        --dev)    DEV=1; shift ;;
        --forget-keys) FORGET_KEYS=1; shift ;;
        --import) IMPORT_PKG="$2"; shift 2 ;;
        # Lay the files out exactly as on a card, in a plain folder, and stop:
        # install.sh installs from there on a machine that is already running.
        --stage) MODE="stage"; BOOT="$2"; shift 2 ;;
        *) BOOT="$1"; shift ;;
    esac
done

if [ "$MODE" = "stage" ]; then
    mkdir -p "$BOOT"
    copy_factory_files "$BOOT"
    echo "Staged sudo $(tr -d ' \t\r\n' < "$SCRIPT_DIR/VERSION") in $BOOT"
    exit 0
fi

if [ -z "$BOOT" ]; then
    BOOT="$(find_boot_volume)" || {
        echo "ERROR: Could not find boot volume."
        usage
        exit 1
    }
fi

[ -d "$BOOT" ] || { echo "ERROR: Not a directory: $BOOT"; exit 1; }
[ "$MODE" = "repair" ] && [ ! -f "$REPAIR" ] && { echo "ERROR: Missing repair-portal.sh"; exit 1; }
[ "$MODE" = "reset" ]  && [ ! -f "$RESET" ]  && { echo "ERROR: Missing factory-reset.sh"; exit 1; }
[ "$MODE" = "retest" ] && [ ! -f "$RETEST" ] && { echo "ERROR: Missing factory-retest.sh"; exit 1; }
[ "$MODE" = "devreset" ] && [ ! -f "$DEVRESET" ] && { echo "ERROR: Missing dev-reset.sh"; exit 1; }
[ "$MODE" = "install" ] && [ ! -f "$FIRSTRUN" ] && { echo "ERROR: Missing firstrun.sh"; exit 1; }

if [ -n "${IMPORT_PKG:-}" ]; then
    [ -f "$IMPORT_PKG" ] || { echo "ERROR: --import file not found: $IMPORT_PKG"; exit 1; }
    [ "$MODE" = "install" ] || { echo "ERROR: --import only works with a fresh install"; exit 1; }
fi

prepare_boot "$BOOT"

if [ -n "${IMPORT_PKG:-}" ]; then
    mkdir -p "$BOOT/import"
    cp "$IMPORT_PKG" "$BOOT/import/openclaw-import.tar.gz"
    echo "Import package staged: an existing OpenClaw agent moves in on first boot"
fi
