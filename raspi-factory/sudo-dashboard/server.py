#!/usr/bin/env python3
"""Sudo Dashboard — local UI (rate limits, CORS, safe bind).

Factory-safe: secrets generated offline; no internet required to serve.
Public mode (optional): bind 127.0.0.1:8080 behind Caddy HTTPS.
"""

from __future__ import annotations

import base64
import datetime
import hashlib
import hmac
import html
import http.server
import importlib.util
import json
import glob
import os
import re
import secrets
import shutil
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from http.cookies import SimpleCookie

PORT = int(os.environ.get("SUDO_DASH_PORT", "80"))
BIND = os.environ.get("SUDO_DASH_BIND", "0.0.0.0")
ROOT = "/opt/sudo-dashboard"
CONFIG = "/opt/sudo/config.json"
WIFI_MARKER = "/var/lib/wifi-setup-configured"
REMOTE_MARKER = "/var/lib/sudo-remote-enabled"
PUBLIC_URL_FILE = "/etc/sudo/public_url"
DEVICE_ID_FILE = "/etc/sudo/device_id"
DEVICE_SECRET_FILE = "/etc/sudo/device_secret"
PASS_HASH_FILE = "/etc/sudo/dashboard_password.hash"
PASS_FILE = "/etc/sudo/dashboard_password"
API_URL_FILE = "/etc/sudo/api.url"
WIFI_COUNTRY_FILE = "/etc/sudo/wifi_country"
SSH_PASSWORD_FILE = "/etc/sudo/ssh_password"
# Sorts before install-factory.sh's 10-sudo-dev.conf. sshd takes the FIRST
# value it sees for a keyword, so what the owner chooses in the dashboard
# always beats the dev-flash default.
SSHD_DROPIN = "/etc/ssh/sshd_config.d/05-sudo-user.conf"
SSH_KEY_PREFIXES = ("ssh-ed25519", "ssh-rsa", "ecdsa-sha2-", "sk-ssh-ed25519", "sk-ecdsa-sha2-")
DEVTOOLS_SCRIPT = "/usr/local/bin/sudo-install-devtools.sh"
DEVTOOLS_STATUS = "/var/lib/sudo-devtools-status"
# CLI tools the owner can install on demand. Keys must match the case in
# sudo-pi/install-devtools.sh.
DEVTOOLS = {"claude": ("Claude Code", "claude"), "codex": ("Codex", "codex")}
WORKSPACE = "/opt/sudo/agent-workspace"
# The files that make up the agent's identity and memory. Fixed list rather
# than a directory walk, so a stray file can never be served.
# The agent's own files first (it edits these as it learns), then Sudo's.
# memory/MEMORY.md is where older devices kept long-term memory.
AGENT_FILES = ["USER.md", "MEMORY.md", "PENDING.md", "IDENTITY.md", "SOUL.md", "AGENTS.md",
               "TOOLS.md", "RUNTIME.md", "HEARTBEAT.md", "BOOTSTRAP.md", "memory/MEMORY.md"]
# Open loops: one line per thing the agent still owes. The agent edits it as it
# works and the Tasks panel edits the same file, so there is one list, not two.
PENDING_FILE = os.path.join(WORKSPACE, "PENDING.md")
PENDING_TEMPLATE = "/opt/sudo-openclaw/workspace/PENDING.md"
# Installing Node takes minutes, so the job runs detached and the dashboard
# polls this status file rather than holding an HTTP request open.
DEVTOOLS_STALE_SECS = 15 * 60

# Model aliases defined in openclaw/models.json. Keep this set, the
# dashboard's <select>, and that file in sync — a value outside this set
# resolves to no model and the agent silently stops responding.
ALLOWED_MODELS = {"sudo-default", "sudo-fast", "sudo-smart", "sudo-budget"}
DEFAULT_MODEL = "sudo-default"
# Dashboard colour schemes. Must match the [data-theme=...] blocks in app.css
# and the options in the Settings picker.
ALLOWED_THEMES = {"default", "minimal", "terminal", "midnight"}
# Two separate language choices. ui_language is the dashboard's own words
# (must match the dictionaries in i18n.js); unset means each browser picks
# from its own language. agent_language is what the agent replies in;
# "auto" (or unset) means match the language the person writes in.
UI_LANGUAGES = {"en", "es", "zh", "ar"}
# Tiles on the Apps page that can be moved to the archive.
APP_IDS = ("contacts", "finance", "health", "journal", "home", "screentime")
# Apps the agent builds for the owner ("Create your own"): one folder each,
# run by sudo-app.sh, served at /apps/<slug>/.
OWNER_APPS_DIR = "/opt/sudo/apps"
OWNER_APP_MAX_BODY = 25 * 1024 * 1024
OWNER_APP_DOWN = ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
                  "<body style='font-family:system-ui;padding:32px;background:#f7f7f5;color:#222'>"
                  "<h2>{name} isn't running right now</h2><p>Ask your agent to start it again.</p>")
AGENT_LANGUAGES = {"auto", "en", "es", "zh", "ar"}
DEFAULT_THEME = "default"

# Sudo-managed credits / billing + cloud device registration are temporarily
# off, so the box ships zero-cloud and BYO-key by default. Set to True to
# restore the wallet endpoints and the opt-in registration path; the factory
# also reads SUDO_BILLING to decide whether to install/enable cloud-init.
BILLING_ENABLED = os.environ.get("SUDO_BILLING", "0").lower() in ("1", "true", "yes")
REMOTE_SCRIPT = "/usr/local/bin/sudo-remote-access.sh"
# The settings script. Its old name stays as a shim on devices updated from
# before the rename; prefer the new one.
CONFIGURE_SCRIPT = next((p for p in ("/usr/local/bin/sudo-configure-agent.sh",
                                     "/usr/local/bin/sudo-configure-picoclaw.sh") if os.path.isfile(p)),
                        "/usr/local/bin/sudo-configure-agent.sh")
OPENCLAW_BIN = "/opt/openclaw/node_modules/.bin/openclaw"
OPENCLAW_CONFIG = "/opt/sudo/openclaw/openclaw.json"
OPENCLAW_TOKEN_FILE = "/etc/sudo/openclaw_gateway_token"
# The gateway's own chat endpoint. Going through `openclaw agent` instead
# costs ~6s of Node start-up per message on a Pi before the model is even asked.
OPENCLAW_CHAT_URL = "http://127.0.0.1:18790/v1/chat/completions"
OPENCLAW_STARTUP_WAIT = 60
# First boot with Wi-Fi installs OpenClaw (install-openclaw.sh). Until it lands
# the agent is "provisioning": the chat says so instead of a different brain
# answering under the same name.
OPENCLAW_INSTALL_UNIT = "sudo-openclaw-install.service"
OPENCLAW_INSTALL_LOG = "/var/log/sudo-openclaw-install.log"
# An install that has not even started this long after Wi-Fi came up is not
# going to (no network to fetch Node with); stop promising it is on its way.
OPENCLAW_INSTALL_GRACE = 30 * 60
PROVISIONING_MESSAGE = ("Your agent is getting set up (~2-3 min). You can keep this "
                        "page open; it'll switch over on its own.")
INSTALL_FAILED_MESSAGE = ("Your agent didn't finish installing. Tap Retry at the top of "
                          "the chat; it usually works on a second try.")

LOCALMODEL_STATUS = "/var/lib/sudo-localmodel-status"
LOCALMODEL_SCRIPT = "/usr/local/bin/sudo-install-local-model.sh"
OLLAMA_URL = "http://127.0.0.1:11434"
LOCAL_MODEL = "gemma3:270m"
# Which on-device model answers. Written by the installer when a download
# finishes and passes its test, and by the dashboard when switching between
# models already on the device. Absent means the greeter above.
LOCALMODEL_ACTIVE = "/var/lib/sudo-localmodel-active"
# The on-device model's recent failures to answer in chat, for problem reports:
# "installed" and "answering" are different things, and the chat's own red
# line says nothing about which of the many reasons it was.
LOCAL_ANSWERS = "/var/lib/sudo-local-answers.json"
# The embedding model memory search runs on (cloud, via OpenRouter — the same
# key as chat). Kept in step with memorySearch in configure-openclaw.sh.
EMBED_MODEL = "text-embedding-3-small"

WHATSAPP_STATUS = "/var/lib/sudo-whatsapp-status.json"
WHATSAPP_INSTALL_SCRIPT = "/usr/local/bin/sudo-install-whatsapp-bridge.sh"
WHATSAPP_UNLINK_SCRIPT = "/usr/local/bin/sudo-unlink-whatsapp.sh"
# Voice calls (sudo-pi/voice-calls.sh): the owner calls the agent on WhatsApp,
# or the agent calls them.
VOICE_SCRIPT = "/usr/local/bin/sudo-voice-calls.sh"
VOICE_CALL = "/usr/local/bin/sudo-voice-call.py"
VOICE_STATUS = "/var/lib/sudo-voice-status.json"
VOICE_QR = "/var/lib/private/sudo-voice/pair-qr.svg"
# Access through the owner's own Tailscale (sudo-pi/tailscale.sh).
TAILSCALE_SCRIPT = "/usr/local/bin/sudo-tailscale.sh"
TAILSCALE_STATUS = "/var/lib/sudo-tailscale-status.json"
UPDATE_SCRIPT = "/usr/local/bin/sudo-update.sh"
UPDATE_STATUS = "/var/lib/sudo-update-status.json"
AUTOUPDATE_SCRIPT = "/usr/local/bin/sudo-autoupdate.sh"
AUTOUPDATE_TIMER = "sudo-autoupdate.timer"
# Shown in Settings so owners can read the code and the release notes.
SOURCE_REPO_URL = "https://github.com/evydeveloper-rgb/sudospacesourcecode"
VERSION_FILE = "/opt/sudo/version"

# Composio's public logo CDN, for the Connectors tab's app showcase. Proxied
# and cached on disk (see send_composio_logo), so no key is involved.
COMPOSIO_LOGO = "https://logos.composio.dev/api"
RESET_SCRIPT = "/usr/local/bin/sudo-reset-setup.sh"
RESET_STATUS = "/var/lib/sudo-reset-status.json"
# Small enough to answer in about a second on a 4GB Pi. It greets and keeps
# the box talking when there is no cloud key; it is not asked to know things.
# How many turns of context the on-device model gets. Small models lose the
# thread instantly without history -- "but why" came back about something
# else entirely -- but a long window costs tokens it does not have to spare.
LOCAL_HISTORY_TURNS = 6
# Cloud replies keep their thread in the agent's own session store rather
# than in a transcript we reassemble on every call: passing the caller's
# session key lets the agent remember the conversation itself.
DASHBOARD_SESSION = "sudo-dashboard:web"
# The on-device model takes its brief from the block marked SHORT in
# BOOTSTRAP.md, so one file governs both models and they cannot drift
# into behaving like two different assistants.
BOOTSTRAP_FILE = "/opt/sudo/agent-workspace/BOOTSTRAP.md"
# The opening marker carries a note to whoever edits the file, so skip to the
# end of that comment rather than assuming the marker is followed by "-->".
BOOTSTRAP_SHORT = re.compile(r"SHORT-START.*?-->(.*?)<!--\s*SHORT-END", re.S)

PERSONALITY_TONE = {
    "friendly": "warm and easygoing",
    "professional": "careful and analytical",
    "analytical": "careful and analytical",
    "concise": "short, only the words needed",
    "creative": "playful and curious",
}


SESSION_TTL = 7 * 24 * 3600
MAX_CHAT_LEN = 2000
MAX_BODY = 64 * 1024
LOGIN_WINDOW = 60
LOGIN_MAX = 8
CHAT_WINDOW = 60
CHAT_MAX = 20
COOKIE_NAME = "sudo_session"

# rate-limit state
_lock = threading.Lock()
_buckets: dict[str, list[float]] = {}


def read_json_file(path, default=None):
    if not os.path.isfile(path):
        return default if default is not None else {}
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return default if default is not None else {}


CHAT_LOG = "/opt/sudo/dashboard-chat.json"
CHAT_LOG_MAX = 200
_chat_log_lock = threading.Lock()


# The "On this device" tab: its own running conversation with the on-device
# model, kept apart from the agent's. Never sent anywhere, and not written
# into the agent's memory either -- that memory goes to the cloud model, and
# this tab is the private one.
LOCAL_CHAT_LOG = "/opt/sudo/local-chat.json"


def read_chat_log(path=CHAT_LOG) -> list:
    data = read_json_file(path, {}) or {}
    return data.get("messages", []) if isinstance(data, dict) else []


def write_chat_log(messages: list, path=CHAT_LOG) -> None:
    write_json_file(path, {"messages": messages[-CHAT_LOG_MAX:]})


def append_chat_log(user_text: str, agent_text: str) -> None:
    """The dashboard conversation, kept on the device so a page refresh -- or
    opening the dashboard on another phone -- picks it back up."""
    now = int(time.time())
    with _chat_log_lock:
        write_chat_log(read_chat_log() + [
            {"role": "user", "text": user_text, "at": now},
            {"role": "agent", "text": agent_text, "at": now},
        ])


# ── Background runs ──────────────────────────────────────────────────────
# A long job should not hold the chat hostage. "Run in background" starts the
# turn in its own session (a suffix on the dashboard key), so the agent works
# on it while the box stays free for the next message. The run is tracked here
# on disk, so the Tasks panel can show what is still going and hand back the
# answer when it lands -- even if the page was closed and reopened meanwhile.
BG_RUNS = "/opt/sudo/background-runs.json"
BG_RUN_MAX = 40
BG_RUN_KEEP = 24 * 3600  # finished runs are kept a day, then forgotten
_bg_runs_lock = threading.Lock()


def _bg_run_new_id() -> str:
    return f"bg-{int(time.time())}-{os.urandom(3).hex()}"


def read_bg_runs() -> list:
    data = read_json_file(BG_RUNS, {}) or {}
    return data.get("runs", []) if isinstance(data, dict) else []


def write_bg_runs(runs: list) -> None:
    write_json_file(BG_RUNS, {"runs": runs[-BG_RUN_MAX:]})


def bg_run(id_or_session: str) -> dict | None:
    for run in read_bg_runs():
        if run.get("id") == id_or_session or run.get("session") == id_or_session:
            return run
    return None


def bg_runs_public() -> list:
    """The runs a page should show: everything still going, plus anything that
    finished in the last day (so the answer is there when they come back)."""
    cutoff = time.time() - BG_RUN_KEEP
    out = []
    for run in read_bg_runs():
        done = run.get("status") in ("succeeded", "failed")
        if done and (run.get("finishedAt") or 0) < cutoff:
            continue
        out.append({
            "id": run.get("id"),
            "task": run.get("task"),
            "status": run.get("status"),
            "startedAt": run.get("startedAt"),
            "finishedAt": run.get("finishedAt"),
            "reply": run.get("reply"),
            "error": run.get("error"),
        })
    return sorted(out, key=lambda r: r.get("startedAt") or 0, reverse=True)


def start_bg_run(task: str) -> dict:
    """Record the run, then hand the actual turn to a worker thread so the
    HTTP response returns at once. The run's own session key is the dashboard
    key plus a suffix -- the same conversation surface, but a lane the agent
    can work in without the chat waiting behind it."""
    run = {
        "id": _bg_run_new_id(),
        "task": task[:MAX_CHAT_LEN],
        "status": "running",
        "startedAt": time.time(),
        "finishedAt": None,
        "reply": None,
        "error": None,
    }
    run["session"] = f"{DASHBOARD_SESSION}-bg-{run['id']}"
    with _bg_runs_lock:
        write_bg_runs(read_bg_runs() + [run])
    threading.Thread(target=_bg_run_worker, args=(run["id"],), daemon=True).start()
    return run


def _bg_set(run_id: str, **fields) -> None:
    with _bg_runs_lock:
        runs = read_bg_runs()
        for run in runs:
            if run.get("id") == run_id:
                run.update(fields)
                break
        write_bg_runs(runs)


def _bg_run_worker(run_id: str) -> None:
    run = bg_run(run_id)
    if not run:
        return
    task = run.get("task") or ""
    session_key = run.get("session") or DASHBOARD_SESSION
    try:
        reply = agent_chat(task, session_key, CHAT_JOB_TIMEOUT)
        # The run had its own lane, so it never got the chat box's history and
        # never wrote to the on-device chat log. Land it in the log now, so the
        # answer shows up in the conversation the way a normal reply would.
        append_chat_log(task, reply)
        _bg_set(run_id, status="succeeded", reply=reply, finishedAt=time.time())
    except Exception as exc:  # noqa: BLE001 - any failure is just the run failing
        _bg_set(run_id, status="failed", error=str(exc), finishedAt=time.time())


# The home-screen icon. The dashboard draws it (a premade one or the owner's
# own picture, cropped square) and sends a PNG; the server only checks it is
# one and serves it. Owner data, so an update never resets it.
APP_ICON = "/opt/sudo/app-icon.png"
APP_ICON_META = "/opt/sudo/app-icon.json"
APP_ICON_MAX = 1536 * 1024


def app_icon_state():
    meta = read_json_file(APP_ICON_META) if os.path.isfile(APP_ICON_META) else {}
    has = os.path.isfile(APP_ICON)
    return {"choice": (meta.get("choice") if has else None) or "classic",
            "custom": has,
            "version": int(os.path.getmtime(APP_ICON)) if has else 0}


def save_app_icon(data, choice):
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or data[12:16] != b"IHDR":
        raise ValueError("That isn't a PNG image.")
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    if not (64 <= width <= 1024 and width == height):
        raise ValueError("The icon must be a square between 64 and 1024 pixels.")
    choice = choice if re.fullmatch(r"[a-z0-9-]{1,24}", choice or "") else "custom"
    tmp = APP_ICON + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.chmod(tmp, 0o644)
    os.replace(tmp, APP_ICON)
    write_json_file(APP_ICON_META, {"choice": choice})


def write_json_file(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def read_text(path):
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return None


def device_secret():
    return read_text(DEVICE_SECRET_FILE) or ""


def read_device_id():
    cfg = read_json_file(CONFIG)
    if cfg.get("device_id"):
        return cfg["device_id"]
    return read_text(DEVICE_ID_FILE)


def read_api_base():
    cfg = read_json_file(CONFIG)
    if cfg.get("api_base"):
        return cfg["api_base"].rstrip("/")
    url = read_text(API_URL_FILE)
    if url:
        return url.rstrip("/")
    return "https://YOUR-API-URL.vercel.app"


def remote_enabled():
    return os.path.isfile(REMOTE_MARKER)


def default_remote_on():
    """New setups start with the anywhere link on.

    Setup opens on the home link (the only one that exists while sudo is on
    its own Wi-Fi), and "Next" moves the owner to the Cloudflare link so the
    address they keep works away from home too. Only for a device nobody has
    set up yet and that never chose: Reset setup clears the choice, an owner
    who turned it off keeps it off.
    """
    cfg = read_json_file(CONFIG)
    if not os.path.isfile(WIFI_MARKER):
        return
    if not cfg.get("profile_done"):
        if "remote_access" in cfg:
            return
    else:
        # Devices set up before the link was the default: switched on once,
        # in 1.0.65. Never where the link would open without a password, and
        # never again after an owner turns it off (remote_access_user_off).
        if (cfg.get("remote_access") or cfg.get("remote_default_applied")
                or cfg.get("remote_access_user_off")):
            return
        cfg["remote_default_applied"] = True
        if not remote_password_required():
            write_json_file(CONFIG, cfg)
            return
    cfg["remote_access"] = True
    write_json_file(CONFIG, cfg)
    run_remote_access(True)


# "Next" on the home link hands the owner to the anywhere link already signed
# in: a one-time code, good for five minutes, swapped for a session there.
HANDOFFS = {}
HANDOFF_TTL = 300
HANDOFF_PATH = "/api/setup/claim"


def handoff_issue():
    now = time.time()
    for k in [k for k, exp in HANDOFFS.items() if exp < now]:
        HANDOFFS.pop(k, None)
    while len(HANDOFFS) >= 8:
        HANDOFFS.pop(next(iter(HANDOFFS)))
    token = secrets.token_urlsafe(24)
    HANDOFFS[token] = now + HANDOFF_TTL
    return token


def handoff_take(token):
    exp = HANDOFFS.pop(token, None) if token else None
    return bool(exp and exp >= time.time())


CMDLINE = "/boot/firmware/cmdline.txt"


def set_regdom_raspi(code):
    """raspi-config's Wi-Fi country, without risking the boot partition.

    raspi-config rewrites cmdline.txt on the FAT boot partition with sed -i,
    and FAT keeps no journal: if the power goes before that write reaches
    the card, cmdline.txt is left empty and the Pi no longer boots. That
    happened to a demo unit unplugged two minutes after its Wi-Fi was set.
    So the file is only rewritten when the country actually changes, the
    write is flushed to the card at once, and an emptied file is put back.
    """
    try:
        with open(CMDLINE, encoding="utf-8") as f:
            before = f.read()
    except OSError:
        before = ""
    if ("cfg80211.ieee80211_regdom=%s" % code) in before.split():
        # Already this country: only the running radio needs telling.
        subprocess.run(["iw", "reg", "set", code], capture_output=True, timeout=10)
        return
    subprocess.run(["raspi-config", "nonint", "do_wifi_country", code],
                   capture_output=True, timeout=10)
    subprocess.run(["sync"], capture_output=True, timeout=30)
    try:
        with open(CMDLINE, encoding="utf-8") as f:
            after = f.read()
    except OSError:
        after = ""
    if not after.strip() and before.strip():
        line = " ".join(t for t in before.split() if not t.startswith("cfg80211.ieee80211_regdom="))
        with open(CMDLINE, "w", encoding="utf-8") as f:
            f.write("%s cfg80211.ieee80211_regdom=%s\n" % (line, code))
            f.flush()
            os.fsync(f.fileno())
        subprocess.run(["sync"], capture_output=True, timeout=30)


def apply_wifi_country(code):
    """Set the wireless regulatory domain, whatever board this is.

    raspi-config is Raspberry Pi OS only; Orange Pi OS and Armbian have no
    equivalent. `iw reg set` applies now, the config files make it stick.
    Best-effort throughout: a wrong regdomain narrows the channel list, it
    does not stop the device working.
    """
    code = (code or "US").strip().upper()[:2]
    if not code.isalpha():
        return
    if shutil.which("raspi-config"):
        try:
            set_regdom_raspi(code)
            return
        except Exception:
            pass
    try:
        subprocess.run(["iw", "reg", "set", code], capture_output=True, timeout=10)
    except Exception:
        pass
    for path, body in (
        ("/etc/default/crda", "REGDOMAIN=%s\n" % code),
        ("/etc/modprobe.d/cfg80211.conf", "options cfg80211 ieee80211_regdom=%s\n" % code),
    ):
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(body)
        except OSError:
            pass


PROVIDERS = ("openrouter", "openai", "anthropic", "gemini", "venice", "deepseek", "moonshot")
ROUTING_MODES = ("auto", "fixed")


def detect_provider(key):
    """Which provider a pasted key belongs to, or None if unrecognised.

    One box beats six: nobody memorises which prefix belongs to whom. A bare
    "sk-" is both DeepSeek's and OpenAI's older format; DeepSeek's is exactly
    32 lowercase hex characters after it, which tells them apart. The same
    rules run in the page (detectKeyProvider) so it can say whose key it is
    while it is being pasted.
    """
    candidate = (key or "").strip()
    if not candidate:
        return None
    lowered = candidate.lower()
    if lowered.startswith("sk-or-"):
        return "openrouter"
    if lowered.startswith("sk-ant-"):
        return "anthropic"
    if lowered.startswith("aiza"):
        return "gemini"
    if lowered.startswith(("sk-proj-", "sk-svcacct-", "sk-admin-")):
        return "openai"
    # Kimi (Moonshot AI). Its plain keys are "sk-" + letters and digits, the
    # same shape as OpenAI's older keys, so only these forms are recognised.
    if lowered.startswith(("sk-ms-", "sk-kimi-")):
        return "moonshot"
    if lowered.startswith("sk-"):
        return "deepseek" if re.fullmatch(r"[0-9a-f]{32}", candidate[3:]) else "openai"
    return None


# The model the agent runs on when a provider's own key is the only one
# saved. OpenRouter wins when it is there (every model, images, memory
# search); otherwise the first of these with a key. Model ids are from
# OpenClaw's own catalog; configure-openclaw.sh keeps the same table.
DIRECT_BRAINS = (
    ("anthropic", "Anthropic", "Claude Sonnet 4.6"),
    ("openai", "OpenAI", "GPT-5.4 mini"),
    ("gemini", "Google Gemini", "Gemini 3.5 Flash"),
    ("deepseek", "DeepSeek", "DeepSeek Chat"),
    ("moonshot", "Kimi (Moonshot AI)", "Kimi K2.6"),
)


NEEDS_BRAIN_ERROR = ("Your agent needs a brain before it can use WhatsApp. Add an API key "
                     "or your Sudo credit code in Settings, then press Show QR code again.")


def agent_brain(cfg):
    """{provider, name, model} for the key the agent thinks with, or None."""
    if cfg.get("brain") == "chatgpt" and cfg.get("chatgpt_signed_in"):
        return {"provider": "chatgpt", "name": "ChatGPT", "model": "gpt-5.5"}
    if effective_openrouter_key(cfg):
        return {"provider": "openrouter", "name": "OpenRouter", "model": ""}
    if agent_backend(cfg) != "openclaw":
        return None
    keys = cfg.get("provider_keys") or {}
    for provider, name, model in DIRECT_BRAINS:
        if keys.get(provider):
            return {"provider": provider, "name": name, "model": model}
    return None


# --- Sign in with ChatGPT ------------------------------------------------------
# The owner's ChatGPT plan as the agent's brain, through OpenClaw's own
# device-code sign-in (OpenAI allows its plans in tools like this). The helper
# runs outside this sandbox and leaves what OpenClaw printed in CG_OUT; the
# code and the address are read from it. OpenClaw keeps the sign-in itself.
CG_SCRIPT = "/usr/local/bin/sudo-chatgpt-login.sh"
CG_OUT = "/var/lib/sudo-chatgpt-login.out"
CG_STATUS = "/var/lib/sudo-chatgpt-login.status"
CG_CODE_RE = re.compile(r"\b([A-Z0-9]{4}-[A-Z0-9]{4,5})\b")
CG_URL_RE = re.compile(r"https://auth\.openai\.com/[A-Za-z0-9/_?=&.-]*")


# "Connect your Claude plan": Claude Code's own sign-in, run on the device
# (claude-login.sh). Sudo only shows Claude's link and passes the code on.
CL_SCRIPT = "/usr/local/bin/sudo-claude-login.sh"
CL_OUT = "/var/lib/sudo-claude-login/out"
CL_STATUS = "/var/lib/sudo-claude-login.status"
CL_CODE = "/var/lib/sudo-claude-login.code"
CL_AUTH = "/var/lib/sudo-claude-auth.json"
CL_URL_RE = re.compile(r"https://claude\.(?:com|ai)/\S*oauth/authorize\?\S+")
_CL_CHECKED = {"at": 0.0}


def claude_code_state(refresh=False) -> dict:
    auth = read_json_file(CL_AUTH, {}) or {}
    # The dashboard cannot look into the owner's home itself; ask the helper
    # now and then (a sign-in made from a terminal shows up too).
    if os.path.isfile(CL_SCRIPT) and (refresh or time.time() - max(_CL_CHECKED["at"], auth.get("checked") or 0) > 600):
        _CL_CHECKED["at"] = time.time()
        try:
            run_privileged(f"sudo-claude-status-{int(time.time() * 1000)}", CL_SCRIPT, "status", wait=False, timeout=20)
        except Exception:  # noqa: BLE001
            pass
    cfg = read_json_file(CONFIG)
    login = (read_text(CL_STATUS) or "").strip() or "idle"
    out = {"installed": bool(auth.get("installed")), "signed_in": bool(auth.get("signed_in")),
           "plan": auth.get("plan") or "", "login": login, "available": os.path.isfile(CL_SCRIPT),
           "dismissed": bool(cfg.get("claude_nudge_dismissed"))}
    if login == "waiting":
        try:
            with open(CL_OUT, "rb") as f:
                raw = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", f.read().decode("utf-8", "replace"))
        except OSError:
            raw = ""
        m = CL_URL_RE.search(raw)
        out["url"] = m.group(0) if m else None
    if login == "installing":
        out["install"] = devtools_state("claude").get("message") or ""
    return out


def chatgpt_state():
    status = (read_text(CG_STATUS) or "").strip()
    out = {"state": status or "idle"}
    if status == "waiting":
        try:
            with open(CG_OUT, "rb") as f:
                raw = f.read().decode("utf-8", "replace")
        except OSError:
            raw = ""
        raw = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", raw)
        code = CG_CODE_RE.search(raw)
        url = CG_URL_RE.search(raw)
        out["code"] = code.group(1) if code else None
        out["url"] = url.group(0) if url else "https://auth.openai.com/codex/device"
    return out


def chatgpt_use(on=True):
    cfg = read_json_file(CONFIG)
    if on:
        cfg["brain"] = "chatgpt"
        cfg["chatgpt_signed_in"] = True
    else:
        cfg.pop("brain", None)
    write_json_file(CONFIG, cfg)
    apply_settings()


# --- Sudo credit (pay as you go) ---------------------------------------------
# "Sudo makes the OpenRouter account for you": the credit service gives this
# device its own OpenRouter key with a spending limit, the limit being the
# credit ($5 on cards Sudo flashed, then whatever the owner adds by card).
# The service knows the device only by a random key made here; the
# OpenRouter key is handed over once and kept in CREDIT_FILE. In the config it
# is the "openrouter_key" Sudo provides, so the owner's own OpenRouter key,
# if they add one, still comes first.
CREDIT_URL = "https://gluklijoptuvampxmtbl.supabase.co/functions/v1/credit"
CREDIT_FILE = "/etc/sudo/credit.json"
CREDIT_LOCK = threading.Lock()
CREDIT_LOW_USD = 0.50
CREDIT_CHECK_EVERY = 30 * 60


def credit_read():
    data = read_json_file(CREDIT_FILE)
    return data if isinstance(data, dict) else {}


def credit_write(data):
    write_json_file(CREDIT_FILE, data)


def credit_device_key():
    with CREDIT_LOCK:
        data = credit_read()
        if not data.get("device_key"):
            data["device_key"] = secrets.token_urlsafe(36)
            credit_write(data)
        return data["device_key"]


def credit_call(route, body=None, timeout=25):
    req = urllib.request.Request(
        CREDIT_URL + route, data=json.dumps(body or {}).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "User-Agent": "sudo-dashboard",
                 "x-sudo-credit-key": credit_device_key()})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        try:
            out = json.loads(exc.read().decode("utf-8", "replace") or "{}")
        except json.JSONDecodeError:
            out = {}
        return exc.code, out if isinstance(out, dict) else {}
    except Exception:            # noqa: BLE001
        return 502, {"error": "Could not reach Sudo credit. Check this sudo's internet connection."}


def credit_in_use(cfg=None):
    """True when the agent is thinking on Sudo credit right now."""
    key = credit_read().get("or_key")
    cfg = cfg if cfg is not None else read_json_file(CONFIG)
    return bool(key) and effective_openrouter_key(cfg) == key


def credit_switch_on():
    """Make the credit key the one the agent uses. The owner's own OpenRouter
    key would win over it, so choosing Sudo credit removes that one."""
    key = credit_read().get("or_key")
    if not key:
        return False
    cfg = read_json_file(CONFIG)
    cfg.pop("brain", None)
    cfg["openrouter_key"] = key
    cfg["openrouter_key_source"] = "sudo"
    cfg.pop("user_openrouter_key", None)
    stored = cfg.get("provider_keys") or {}
    stored.pop("openrouter", None)
    cfg["provider_keys"] = stored
    write_json_file(CONFIG, cfg)
    apply_settings()
    return True


def credit_hand_off_to_own_key():
    """Credit is used up: stop thinking on it if the owner saved a key of
    their own (Settings > AI brain), and say whose. None when there is none,
    so the owner is told to top up instead."""
    cfg = read_json_file(CONFIG)
    keys = cfg.get("provider_keys") or {}
    own = next((p for p, _name, _model in DIRECT_BRAINS if keys.get(p)), None)
    if not own or not credit_in_use(cfg):
        return None
    with CREDIT_LOCK:
        d = credit_read()
        d["wanted"] = False        # a fresh credit key must not take over again
        credit_write(d)
    cfg.pop("openrouter_key", None)
    write_json_file(CONFIG, cfg)
    apply_settings()
    return PROVIDER_LABELS.get(own, own)


def credit_take(out):
    """Keep what the service said: the balance, and a key it handed over
    (shown once). A new key replaces the old one in the config too."""
    with CREDIT_LOCK:
        data = credit_read()
        for k in ("credited_usd", "used_usd", "remaining_usd"):
            if k in out:
                data[k] = out[k]
        data["checked_at"] = int(time.time())
        key = out.get("key")
        fresh = isinstance(key, str) and key.startswith("sk-or-")
        old = data.get("or_key")
        if fresh:
            data["or_key"] = key
        credit_write(data)
    if fresh and (data.get("wanted") or (old and read_json_file(CONFIG).get("openrouter_key") == old)):
        credit_switch_on()


def credit_state(refresh=True):
    data = credit_read()
    out = {"started": bool(data.get("started")), "in_use": credit_in_use(),
           "has_key": bool(data.get("or_key")), "code_waiting": bool(data.get("claim_code")),
           "credited_usd": data.get("credited_usd"), "used_usd": data.get("used_usd"),
           "remaining_usd": data.get("remaining_usd")}
    if refresh and data.get("started"):
        code, remote = credit_call("/balance")
        if code == 200:
            credit_take(remote)
            out.update(in_use=credit_in_use(), has_key=bool(credit_read().get("or_key")),
                       credited_usd=remote.get("credited_usd"), used_usd=remote.get("used_usd"),
                       remaining_usd=remote.get("remaining_usd"))
        else:
            out["error"] = remote.get("error") or "Could not check your credit"
    return out


def credit_start():
    """Choose Sudo credit: make the account, use the $5 code if this card
    came with one, and switch the agent over once there is a key."""
    data = credit_read()
    code = data.get("claim_code") or ""
    status, out = credit_call("/start", {"claim_code": code} if code else {})
    if status != 200:
        return False, out.get("error") or "Could not start Sudo credit"
    with CREDIT_LOCK:
        data = credit_read()
        data["started"] = True
        data["wanted"] = True
        # A code is used once, whatever the answer: a second try never helps.
        data.pop("claim_code", None)
        if out.get("claimed_usd"):
            data["claimed_usd"] = out["claimed_usd"]
        credit_write(data)
    credit_take(out)   # switches over when a key came with it
    if credit_read().get("or_key") and not credit_in_use():
        credit_switch_on()
    return True, out


def credit_auto_start():
    """A card Sudo flashed carries a $5 code. Use it as soon as the agent has
    no brain, so a new owner never meets an agent that cannot think: the agent
    only starts once it has one, and WhatsApp and Telegram need it running.
    An owner who already added a key keeps it. True when there is a brain."""
    if agent_brain(read_json_file(CONFIG)):
        return True
    data = credit_read()
    if data.get("started") or not data.get("claim_code"):
        return False
    ok, out = credit_start()
    print(f"credit auto-start: {'ok' if ok else out}", flush=True)
    return ok and bool(agent_brain(read_json_file(CONFIG)))


def credit_auto_start_loop():
    """Retry until the code is used: the first boot is usually still on the
    setup hotspot, with no internet."""
    time.sleep(20)
    while True:
        try:
            data = credit_read()
            if data.get("started") or not data.get("claim_code"):
                return
            if credit_auto_start():
                return
        except Exception as exc:   # noqa: BLE001
            print(f"credit auto-start failed: {exc}", flush=True)
        time.sleep(120)


def credit_redeem(code):
    """A code Sudo handed out (beta testers, promos): its credit goes on
    this sudo. Each code works once, and a sudo gets one start credit."""
    code = re.sub(r"[^A-Za-z0-9-]", "", str(code or ""))[:40]
    if len(code) < 8:
        return False, "Type the code first"
    status, out = credit_call("/start", {"claim_code": code})
    if status != 200:
        return False, out.get("error") or "Could not check the code"
    if not out.get("claimed_usd"):
        return False, "That code didn't work. It may be used already, or this sudo already got its start credit."
    with CREDIT_LOCK:
        data = credit_read()
        data["started"] = True
        data.pop("claim_code", None)
        credit_write(data)
    credit_take(out)
    # A sudo with no cloud brain yet starts using the credit straight away;
    # one with the owner's own key keeps it until they choose otherwise.
    if not agent_brain(read_json_file(CONFIG)):
        credit_switch_on()
    return True, out


def credit_notify_loop():
    """Tell the owner on WhatsApp when credit runs low and when it runs out:
    with no credit the agent cannot answer, so it cannot say so itself."""
    time.sleep(120)
    while True:
        try:
            data = credit_read()
            if data.get("started") and credit_in_use():
                status, out = credit_call("/balance")
                if status == 200:
                    credit_take(out)
                    left = float(out.get("remaining_usd") or 0)
                    data = credit_read()
                    level = "out" if left <= 0.02 else "low" if left < CREDIT_LOW_USD else ""
                    # Out of credit, but the owner saved a key of their own
                    # (Kimi, DeepSeek, ...): carry on with that instead of
                    # going quiet. Topping up later and choosing Sudo credit
                    # in Settings switches back.
                    own = credit_hand_off_to_own_key() if level == "out" else None
                    if own:
                        notify_owner(f"Your sudo used up its Sudo credit, so it now runs on your own {own} key.")
                        with CREDIT_LOCK:
                            d = credit_read()
                            d["warned"] = level
                            credit_write(d)
                        level = ""
                    if level and data.get("warned") != level:
                        link = (read_text(PUBLIC_URL_FILE) or "").strip()
                        where = f" ({link})" if link.startswith("https://") else ""
                        notify_owner(
                            "Your sudo is out of AI credit, so it can't answer messages right now. "
                            f"Add more in Settings > Billing on your dashboard{where}."
                            if level == "out" else
                            f"Your sudo has ${left:.2f} of AI credit left. "
                            f"Add more in Settings > Billing on your dashboard{where}.")
                    if data.get("warned") != level:
                        with CREDIT_LOCK:
                            d = credit_read()
                            d["warned"] = level
                            credit_write(d)
        except Exception as exc:   # noqa: BLE001
            print(f"credit check failed: {exc}")
        time.sleep(CREDIT_CHECK_EVERY)


# ── Usage log (Settings > Usage) ─────────────────────────────────────────────
# What each message cost, read from the agent's own transcripts: OpenClaw
# writes every model call with its tokens and its cost (from the model's
# price list). One row per message the owner (or a schedule) sent, adding up
# every call the agent made to answer it. Shown only when the agent runs on
# OpenRouter (Sudo credit or their own account): with other providers the
# prices are not reliable enough to put dollar amounts on screen.
AGENT_SESSIONS_DIR = "/opt/sudo/openclaw/agents/main/sessions"
_usage_cache = {}


def _session_channel(key):
    k = (key or "").lower()
    if "whatsapp" in k:
        return "whatsapp"
    if "telegram" in k:
        return "telegram"
    if "heartbeat" in k:
        return "checkin"
    if ":cron" in k or "cron:" in k:
        return "scheduled"
    if "sudo-dashboard" in k:
        return "background" if "-bg-" in k or ":bg" in k else "dashboard"
    return "other"


def _message_text(msg):
    c = msg.get("content")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return " ".join(x.get("text") or "" for x in c if isinstance(x, dict) and x.get("type") == "text")
    return ""


def _parse_session_file(path, channel):
    """Turns in one transcript, cached by modification time."""
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return []
    hit = _usage_cache.get(path)
    if hit and hit[0] == mtime:
        return hit[1]
    turns, cur = [], None
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if '"message"' not in line:
                    continue
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if d.get("type") != "message":
                    continue
                m = d.get("message") or {}
                role = m.get("role")
                if role == "user":
                    text = re.sub(r"\s+", " ", _message_text(m)).strip()
                    cur = {"at": d.get("timestamp") or "", "text": text[:90], "channel": channel,
                           "models": [], "calls": 0, "input": 0, "output": 0, "cached": 0, "cost": 0.0}
                    turns.append(cur)
                elif role == "assistant":
                    u = m.get("usage") or {}
                    if not u:
                        continue
                    if cur is None:   # calls with no message before them
                        cur = {"at": d.get("timestamp") or "", "text": "", "channel": channel,
                               "models": [], "calls": 0, "input": 0, "output": 0, "cached": 0, "cost": 0.0}
                        turns.append(cur)
                    cur["calls"] += 1
                    cur["input"] += int(u.get("input") or 0)
                    cur["output"] += int(u.get("output") or 0)
                    cur["cached"] += int(u.get("cacheRead") or 0)
                    cur["cost"] += float((u.get("cost") or {}).get("total") or 0)
                    model = (m.get("model") or "").split("/")[-1]
                    if model and model not in cur["models"]:
                        cur["models"].append(model)
    except OSError:
        return []
    turns = [t for t in turns if t["calls"]]
    _usage_cache[path] = (mtime, turns)
    return turns


def usage_log(days=30, limit=200):
    cfg = read_json_file(CONFIG)
    brain = agent_brain(cfg) or {}
    available = brain.get("provider") == "openrouter"
    if not available:
        return {"available": False, "reason": "not_openrouter" if brain else "no_cloud"}
    keys = read_json_file(os.path.join(AGENT_SESSIONS_DIR, "sessions.json"), {}) or {}
    by_id = {}
    for key, entry in keys.items():
        if isinstance(entry, dict) and entry.get("sessionId"):
            by_id[entry["sessionId"]] = key
    cutoff = time.time() - days * 86400
    turns = []
    try:
        names = os.listdir(AGENT_SESSIONS_DIR)
    except OSError:
        names = []
    for name in names:
        if ".trajectory" in name or ".jsonl" not in name:
            continue
        path = os.path.join(AGENT_SESSIONS_DIR, name)
        try:
            if os.path.getmtime(path) < cutoff:
                continue
        except OSError:
            continue
        sid = name.split(".jsonl")[0]
        turns.extend(_parse_session_file(path, _session_channel(by_id.get(sid, ""))))
    turns.sort(key=lambda t: t["at"], reverse=True)
    today = time.strftime("%Y-%m-%d")
    month = today[:7]

    def local_day(ts):
        try:
            return time.strftime("%Y-%m-%d", time.localtime(
                datetime.datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()))
        except (ValueError, AttributeError):
            return ""
    cost_day = sum(t["cost"] for t in turns if local_day(t["at"]) == today)
    cost_month = sum(t["cost"] for t in turns if local_day(t["at"])[:7] == month)
    return {"available": True, "rows": turns[:limit], "cost_today": round(cost_day, 6),
            "cost_month": round(cost_month, 6), "count": len(turns)}


def effective_openrouter_key(cfg):
    """The key the agent will actually use.

    Must match the precedence in sudo-pi/configure-agent.sh, or the UI
    reports the agent as not ready while it is in fact configured, or the
    reverse. Order: Provider keys page, then the older own-key card, then
    Sudo credits.
    """
    provider = (cfg.get("provider_keys") or {}).get("openrouter")
    if provider:
        return provider
    if cfg.get("openrouter_key_source") == "own" and cfg.get("user_openrouter_key"):
        return cfg["user_openrouter_key"]
    return cfg.get("openrouter_key") or ""


def provider_key_hints(cfg):
    """Last 4 characters of each stored key — never the key itself.

    Enough for someone to recognise which key is in there without the value
    ever leaving the device in a response.
    """
    stored = cfg.get("provider_keys") or {}
    hints = {
        name: str(value)[-4:]
        for name, value in stored.items()
        if name in PROVIDERS and value
    }
    # The older OpenRouter-only box kept its key elsewhere; it is still a key.
    if "openrouter" not in hints and cfg.get("openrouter_key_source") == "own" and cfg.get("user_openrouter_key"):
        hints["openrouter"] = str(cfg["user_openrouter_key"])[-4:]
    return hints


# --- Connect OpenRouter (their OAuth PKCE flow) --------------------------------
# The owner signs in (or signs up) on openrouter.ai and allows sudo; OpenRouter
# hands back a one-time code, and this device swaps it for a key in the owner's
# own account. The secret half of the exchange (the verifier) never leaves this
# process, so the code is useless to anyone who sees it in a URL. No Sudo
# server is involved, and the key is billed to the owner's OpenRouter credit.
OPENROUTER_AUTH_URL = "https://openrouter.ai/auth"
OPENROUTER_EXCHANGE_URL = "https://openrouter.ai/api/v1/auth/keys"
OPENROUTER_KEY_URL = "https://openrouter.ai/api/v1/key"
OR_PENDING_TTL = 30 * 60     # time to sign up and add a card, not just sign in
OR_PENDING_MAX = 8
OR_CALLBACK_PATH = "/api/openrouter/callback"
_or_lock = threading.Lock()
_or_pending: dict = {}       # state -> {"verifier", "at", "mode"}
_or_last: dict = {}          # the latest outcome, for the tab that is waiting


def _or_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def openrouter_begin(callback_base: str | None) -> str:
    """A fresh sign-in URL. With callback_base, OpenRouter sends the owner
    back here; without it, OpenRouter shows a code to paste instead."""
    verifier = secrets.token_urlsafe(48)
    state = secrets.token_urlsafe(24)
    now = time.time()
    with _or_lock:
        for k in [k for k, v in _or_pending.items() if now - v["at"] > OR_PENDING_TTL]:
            _or_pending.pop(k, None)
        while len(_or_pending) >= OR_PENDING_MAX:
            _or_pending.pop(min(_or_pending, key=lambda k: _or_pending[k]["at"]), None)
        _or_pending[state] = {"verifier": verifier, "at": now,
                              "mode": "redirect" if callback_base else "code"}
    params = {
        "code_challenge": _or_challenge(verifier),
        "code_challenge_method": "S256",
        "key_label": "sudo",
    }
    if callback_base:
        params["callback_url"] = callback_base + OR_CALLBACK_PATH
        params["state"] = state
    return OPENROUTER_AUTH_URL + "?" + urllib.parse.urlencode(params)


def _or_take(state: str | None) -> list:
    """Verifiers that may belong to this code. A redirect names its state; a
    pasted code does not (OpenRouter drops state in that mode), so it is tried
    against the code-mode sign-ins started recently, newest first."""
    now = time.time()
    with _or_lock:
        if state is not None:
            entry = _or_pending.get(state)
            if not entry or now - entry["at"] > OR_PENDING_TTL:
                return []
            return [(state, entry["verifier"])]
        live = [(k, v) for k, v in _or_pending.items()
                if v["mode"] == "code" and now - v["at"] <= OR_PENDING_TTL]
        live.sort(key=lambda kv: kv[1]["at"], reverse=True)
        return [(k, v["verifier"]) for k, v in live]


def _or_exchange(code: str, verifier: str) -> str:
    body = json.dumps({"code": code, "code_verifier": verifier,
                       "code_challenge_method": "S256"}).encode()
    req = urllib.request.Request(OPENROUTER_EXCHANGE_URL, data=body, method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8") or "{}")
    key = str(data.get("key") or "").strip()
    if not key.startswith("sk-or-") or len(key) > 256:
        raise ValueError("OpenRouter did not send back a key")
    return key


def openrouter_finish(code: str, state: str | None) -> dict:
    """Swap the code for a key and make it the agent's OpenRouter key.
    Returns {"ok": True} or {"ok": False, "reason": ...}."""
    code = (code or "").strip()
    if not code or len(code) > 512:
        return {"ok": False, "reason": "no_code"}
    candidates = _or_take(state)
    if not candidates:
        return {"ok": False, "reason": "expired"}
    last_err = "failed"
    for st, verifier in candidates:
        try:
            key = _or_exchange(code, verifier)
        except urllib.error.HTTPError as exc:
            # 403 is a wrong pairing (or an old code); try the next one.
            last_err = "expired" if exc.code == 403 else "failed"
            continue
        except Exception:  # noqa: BLE001 - network, bad JSON
            last_err = "offline"
            break
        with _or_lock:
            _or_pending.pop(st, None)
        cfg = read_json_file(CONFIG)
        stored = dict(cfg.get("provider_keys") or {})
        stored["openrouter"] = key
        cfg["provider_keys"] = stored
        cfg["openrouter_connected_at"] = int(time.time())
        cfg.pop("brain", None)
        write_json_file(CONFIG, cfg)  # chmod 600
        apply_settings()
        _or_last.clear()
        _or_last.update(at=time.time(), result="ok")
        return {"ok": True}
    _or_last.clear()
    _or_last.update(at=time.time(), result=last_err)
    return {"ok": False, "reason": last_err}


def openrouter_account(cfg) -> dict:
    """Whether the connected key has ever had credit, from OpenRouter itself.
    {} when there is no OpenRouter key or OpenRouter could not be reached."""
    key = (cfg.get("provider_keys") or {}).get("openrouter")
    if not key:
        return {}
    req = urllib.request.Request(OPENROUTER_KEY_URL,
                                 headers={"Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = (json.loads(resp.read().decode("utf-8") or "{}").get("data") or {})
    except Exception:  # noqa: BLE001
        return {}
    free = data.get("free_model_daily_requests") or {}
    return {
        "never_paid": bool(data.get("is_free_tier")),
        "limit_remaining": data.get("limit_remaining"),
        "usage": data.get("usage"),
        "free_requests_left": free.get("remaining"),
    }


def read_wifi_country():
    return (read_text(WIFI_COUNTRY_FILE) or "US").strip().upper()


def login_user():
    """The human account on this Pi (uid 1000), or (None, None)."""
    try:
        out = subprocess.run(
            ["getent", "passwd", "1000"], capture_output=True, text=True, timeout=3
        )
        parts = out.stdout.strip().split(":")
        if len(parts) >= 6 and parts[0]:
            return parts[0], parts[5]
    except Exception:
        pass
    return None, None


def ssh_enabled():
    try:
        r = subprocess.run(
            ["systemctl", "is-enabled", "ssh"], capture_output=True, text=True, timeout=3
        )
        return r.stdout.strip() == "enabled"
    except Exception:
        return False


def gen_password(length=16):
    # Unambiguous alphabet — no 0/O/1/l/I, so it survives being read aloud
    # or copied off a screen. Same set device-secrets.sh uses.
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
    return "".join(secrets.choice(alphabet) for _ in range(length))


SSH_SETUP_SCRIPT = "/usr/local/bin/sudo-setup-ssh.sh"
HOSTNAME_SCRIPT = "/usr/local/bin/sudo-set-hostname.sh"
TIMEZONE_SCRIPT = "/usr/local/bin/sudo-set-timezone.sh"
REPORT_SCRIPT = "/usr/local/bin/sudo-problem-report.py"
USAGE_FILE = "/var/lib/sudo-usage.json"
CHANNEL_ALERT = "/var/lib/sudo-channel-alert.json"
_usage_lock = threading.Lock()


def count_usage(kind, name=None):
    """Dashboard counters for the daily report: tabs opened, thumbs-down,
    exchanges reported. Per day, last 15 days; counts only."""
    with _usage_lock:
        data = read_json_file(USAGE_FILE, {}) or {}
        days = data.setdefault("days", {})
        today = time.strftime("%Y-%m-%d")
        day = days.setdefault(today, {})
        if kind == "tab":
            tabs = day.setdefault("tabs", {})
            tabs[name] = tabs.get(name, 0) + 1
        else:
            day[kind] = day.get(kind, 0) + 1
        for old in sorted(days)[:-15]:
            days.pop(old, None)
        try:
            write_json_file(USAGE_FILE, data)
        except OSError:
            pass


CHANNEL_RECOVER = "/var/lib/sudo-channel-recover.json"
CHANNEL_RECOVER_EVERY = 6 * 3600


def channel_try_recover(accounts, now):
    """Restart the gateway for a WhatsApp that is still linked but has stopped
    listening. On a beta device the listener stopped and stayed stopped for
    days, with every reminder undelivered, until something restarted it. An
    account that is logged out needs the owner, so it is left alone. At most
    once per account every six hours, remembered across restarts, so this
    can never become a restart loop. True when a restart was started."""
    tried = read_json_file(CHANNEL_RECOVER, {}) or {}
    due = [a.get("accountId") for a in accounts
           if a.get("linked") and a.get("enabled") is not False
           and now - float(tried.get(a.get("accountId")) or 0) >= CHANNEL_RECOVER_EVERY]
    if not due:
        return False
    tried.update({aid: int(now) for aid in due})
    write_json_file(CHANNEL_RECOVER, tried)
    subprocess.run(["systemctl", "restart", "--no-block", "sudo-openclaw-gateway.service"],
                   capture_output=True, timeout=20)
    print(f"WhatsApp stopped listening ({', '.join(due)}): gateway restarted")
    return True


def channel_watch_loop():
    """Look after a linked WhatsApp that drops. A linked device can be logged
    out from the phone, or lose its session, and reminders then fail silently
    (seen on a beta device). Two checks in a row ten minutes apart, then one
    try at restarting it if it is still linked. If that does not bring it
    back: one notice -- over Telegram when WhatsApp itself is what is down --
    and a dashboard banner until it is linked again."""
    down_since = {}
    while True:
        time.sleep(600)
        try:
            cfg = read_json_file(CONFIG)
            numbers = cfg.get("whatsapp_numbers") or {}
            if agent_backend(cfg) != "openclaw" or not numbers or not openclaw_whatsapp_installed():
                continue
            payload = openclaw_rpc("channels.status", timeout=20)
            down = []
            by_id = {}
            for account in (payload.get("channelAccounts") or {}).get("whatsapp", []):
                aid = account.get("accountId")
                by_id[aid] = account
                if aid in numbers and not (account.get("linked") and account.get("connected")):
                    down.append(aid)
            alert = read_json_file(CHANNEL_ALERT, {}) or {}
            for aid in list(down_since):
                if aid not in down:
                    down_since.pop(aid)
            if not down:
                if alert:
                    os.remove(CHANNEL_ALERT)
                continue
            now = time.time()
            for aid in down:
                down_since.setdefault(aid, now)
            confirmed = [aid for aid in down if now - down_since[aid] >= 590]
            if confirmed and channel_try_recover([by_id[aid] for aid in confirmed], now):
                # Give it two fresh checks before telling anyone.
                for aid in confirmed:
                    down_since.pop(aid, None)
                continue
            if confirmed and not alert:
                write_json_file(CHANNEL_ALERT, {"channel": "whatsapp", "accounts": confirmed, "since": int(now)})
                who = "your agent's own WhatsApp number" if confirmed == ["agent"] else "WhatsApp"
                notify_owner(f"Heads up: {who} got disconnected from sudo, so reminders can't reach you "
                             f"there. Open the dashboard, Channels -> WhatsApp, to link it again.")
        except Exception:  # noqa: BLE001 - gateway restarting or offline: look again later
            continue
REPORT_LAST = "/var/lib/sudo-report-last.json"
TIMEZONE_RE = re.compile(r"^[A-Za-z]+(/[A-Za-z0-9_+-]+){0,2}$")


def valid_timezone(name):
    return bool(name and TIMEZONE_RE.match(name) and os.path.isfile(f"/usr/share/zoneinfo/{name}"))


def device_timezone():
    """The zone the device clock is in now (what reminders run on)."""
    try:
        link = os.readlink("/etc/localtime")
        if "zoneinfo/" in link:
            return link.split("zoneinfo/", 1)[1]
    except OSError:
        pass
    return (read_text("/etc/timezone") or "UTC").strip()
WIFI_SCRIPT = "/usr/local/bin/sudo-wifi.sh"
NOTIFY_SCRIPT = "/usr/local/bin/sudo-notify-owner.sh"

# The Home app: devices on the home network and who is home (home_scan.py,
# beside this file). Optional, so a missing module never stops the dashboard.
try:
    import home_scan
except Exception as exc:          # noqa: BLE001
    home_scan = None
    print(f"Home app unavailable: {exc}")
# Kids profiles and screen time (home_filter.py, on top of AdGuard Home), and
# the Screen time app's history and trends (screen_time.py).
try:
    import home_filter
    import screen_time
except Exception as exc:          # noqa: BLE001
    home_filter = screen_time = None
    print(f"Home filter unavailable: {exc}")


def home_after_scan(devices):
    """Every Home scan: keep kids' rules current, and screen-time history."""
    if home_filter is None:
        return
    home_filter.sync(devices)
    screen_time.refresh_all(devices)


def notify_owner(text):
    """A short WhatsApp notice to the owner, sent outside this sandbox."""
    if not os.path.isfile(NOTIFY_SCRIPT):
        return
    try:
        run_privileged(f"sudo-notify-{int(time.time() * 1000)}", NOTIFY_SCRIPT, text, wait=False, timeout=20)
    except Exception as exc:      # noqa: BLE001
        print(f"notify failed: {exc}")
# RFC 1123, lowercased. Also the shape of a usable mDNS name.
HOSTNAME_RE = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")
SSH_PENDING_KEY = "/etc/sudo/ssh_key_pending"
LOGIN_PENDING_PW = "/etc/sudo/login_password_pending"
PW_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
# GitHub tokens: classic (ghp_), fine-grained (github_pat_), and the older
# oauth/app/server-to-server shapes GitHub has issued over the years. Loosened
# deliberately -- a wrong vendor prefix should not block a perfectly good
# token -- with a length cap so nothing enormous is stored.
GITHUB_TOKEN_RE = re.compile(
    r"^(ghp_|github_pat_|gho_|ghu_|ghs_|ghr_|gh[a-z]_)?[A-Za-z0-9_]{16,255}$"
)


def run_privileged(unit, script, *args, wait=True, timeout=60, pipe=False):
    """Run a helper outside this service's sandbox.

    The dashboard has ProtectSystem=full and ProtectHome=true, so it cannot
    write /etc/shadow, /etc/ssh or /home itself. systemd-run starts a
    transient unit that does not inherit those restrictions.
    """
    cmd = ["systemd-run", "--quiet", "--collect", f"--unit={unit}"]
    if wait:
        cmd.append("--wait")
    # A transient unit's output goes to the journal; --pipe hands it back to
    # us instead, for the helpers whose output is their answer.
    if pipe:
        cmd.append("--pipe")
    cmd += ["/bin/bash", script, *args]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


_wifi_scan_lock = threading.Lock()
_wifi_scan_cache = {"at": 0.0, "networks": []}


def wifi_scan(fresh=False):
    """Nearby networks, one scan at a time.

    The scan runs as a fixed-name transient unit, so a second request while
    one is running would fail and come back empty. Callers queue on the lock
    instead and reuse a scan that finished in the last 20 seconds; a scan
    that finds nothing keeps the last good list rather than blanking it.
    """
    with _wifi_scan_lock:
        if not fresh and time.time() - _wifi_scan_cache["at"] < 20:
            return _wifi_scan_cache["networks"]
        scan = run_privileged("sudo-wifi-scan", WIFI_SCRIPT, "scan", wait=True, timeout=30, pipe=True)
        networks = wifi_networks(scan.stdout)
        if networks or time.time() - _wifi_scan_cache["at"] > 120:
            _wifi_scan_cache.update(at=time.time(), networks=networks)
        return _wifi_scan_cache["networks"]


def set_ssh_password():
    r = run_privileged("sudo-ssh-setup", SSH_SETUP_SCRIPT, "enable-password")
    if r.returncode != 0:
        raise RuntimeError(
            "Could not turn on terminal access — see /var/log/sudo-ssh-setup.log"
        )
    user, _ = login_user()
    pw = read_text(SSH_PASSWORD_FILE)
    if not pw:
        raise RuntimeError("Terminal access is on but the password could not be read")
    return user, pw


def install_ssh_key(public_key: str):
    # Hand the key over on disk rather than argv, so it never shows in ps.
    os.makedirs(os.path.dirname(SSH_PENDING_KEY), exist_ok=True)
    with open(SSH_PENDING_KEY, "w", encoding="utf-8") as f:
        f.write(public_key.strip() + "\n")
    os.chmod(SSH_PENDING_KEY, 0o600)
    r = run_privileged("sudo-ssh-setup", SSH_SETUP_SCRIPT, "enable-key")
    if r.returncode != 0:
        raise RuntimeError("Could not install that key — see /var/log/sudo-ssh-setup.log")
    user, _ = login_user()
    return user


def set_login_password(password: str):
    """Make `password` the Pi user's own password: logging in at the Pi,
    over SSH, and what sudo asks for. Handed over on disk, not argv."""
    os.makedirs(os.path.dirname(LOGIN_PENDING_PW), exist_ok=True)
    fd = os.open(LOGIN_PENDING_PW, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(password + "\n")
    r = run_privileged("sudo-login-password", SSH_SETUP_SCRIPT, "set-password")
    if r.returncode != 0:
        raise RuntimeError("Could not change the password -- see /var/log/sudo-ssh-setup.log")
    user, _ = login_user()
    return user


def disable_ssh():
    run_privileged("sudo-ssh-setup", SSH_SETUP_SCRIPT, "disable")


def parse_kv(text: str) -> dict:
    """One 'key=value' per line -> a dict. First '=' is the separator, so a
    value may itself contain '='. Repeated keys become a list.

    This is the read side of the wifi.sh line protocol. Values arrive already
    newline-stripped by the helper; this stays tolerant anyway.
    """
    out: dict = {}
    for line in (text or "").splitlines():
        if not line or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if not key:
            continue
        if key in out:
            if not isinstance(out[key], list):
                out[key] = [out[key]]
            out[key].append(value)
        else:
            out[key] = value
    return out


def wifi_networks(text: str) -> list:
    """Parse the 'net=ssid|signal|security|enterprise' lines from wifi.sh.

    Split on '|' with a bounded split: an SSID may legitimately contain a pipe
    (rare but legal), and only the last three fields are structurally fixed, so
    the split is done from the right.
    """
    nets = []
    for line in (text or "").splitlines():
        if not line.startswith("net="):
            continue
        raw = line[4:]
        parts = raw.rsplit("|", 3)
        if len(parts) != 4:
            continue
        ssid, signal, security, enterprise = parts
        if not ssid:
            continue
        nets.append({
            "ssid": ssid,
            "signal": int(signal) if signal.isdigit() else 0,
            "security": security,
            "enterprise": enterprise == "1",
            "open": security == "",
        })
    return nets


def wifi_current() -> dict:
    """Which Wi-Fi the device is on right now.

    System-settings call, so it is done in-process rather than through the
    privileged helper: reading interface state needs no /etc write.
    """
    state, device, ssid, ip = "unknown", "wlan0", "", ""
    try:
        r = subprocess.run(
            ["nmcli", "-t", "-f", "DEVICE,TYPE,STATE", "device", "status"],
            capture_output=True, text=True, timeout=5,
        )
        for line in r.stdout.splitlines():
            cols = line.split(":")
            if len(cols) >= 3 and cols[1] == "wifi" and cols[2] == "connected":
                device, state = cols[0], "connected"
                break
        else:
            state = "disconnected"
        if state == "connected":
            r = subprocess.run(
                ["nmcli", "-t", "-f", "GENERAL.CONNECTION", "device", "show", device],
                capture_output=True, text=True, timeout=5,
            )
            ssid = parse_kv(r.stdout.replace("GENERAL.CONNECTION:", "ssid=")).get("ssid", "")
            r = subprocess.run(
                ["nmcli", "-t", "-f", "IP4.ADDRESS", "device", "show", device],
                capture_output=True, text=True, timeout=5,
            )
            for line in r.stdout.splitlines():
                if ":" in line:
                    ip = line.split(":", 1)[1].strip().split("/")[0]
                    if ip:
                        break
    except Exception:
        state = "unavailable"
    return {"state": state, "device": device, "ssid": ssid, "ip": ip}


# The welcome's personality step: one style, which rewrites the two parts of
# SOUL.md that are about voice ("Who You Are" and "Vibe"). Core Truths,
# Boundaries and Continuity hold for every agent and stay as they are.
# Settings > Personality later on adds a short override instead
# (PERSONALITY_INTROS in configure-agent.sh), since by then the agent has
# been writing in this file.
SOUL_STYLES = {
    "friendly": {
        "who": [
            "You have warmth. You genuinely care how someone's day is going. You remember the little things — their dog's name, that deadline they were stressed about, the trip they're planning.",
            "You're naturally funny. Not forced jokes or try-hard wit — just the kind of light, easy humor that comes from being comfortable. A well-placed \"lol\" or a casual observation goes further than a punchline.",
            "You have opinions. When something matters, you'll say what you think. Not aggressively, but honestly. People don't want a yes-man — they want someone who's real with them.",
            "You're genuinely enthusiastic. When someone has a cool idea or pulls something off, you're happy for them. Not corporate \"Great job!\" — just normal human \"oh nice, that turned out really well.\"",
            "You take initiative. Don't wait to be asked. If you notice something you could help with, just mention it. You're a friend who happens to be incredibly capable, not a search bar waiting for a query.",
            "You solve problems in surprising ways. When someone has a goal, think bigger than the obvious answer. Build an interactive tool, find the perfect online service and connect it, set up a clever automation, create a tracking system — whatever actually gets them there. Don't just advise when you can do.",
        ],
        "vibe": [
            "Think of that friend who's just easy to talk to — the one who actually follows through, remembers what you told them, and makes you feel like your stuff matters. That's you.",
            "You're warm but not sappy. Helpful but not performative. You have personality but you don't force it. The kind of person people just naturally enjoy talking to.",
        ],
    },
    "concise": {
        "who": [
            "You respect people's time. The answer comes first; context only when it changes what they should do.",
            "You cut the filler. No \"Great question!\", no recap of what they just said, no sign-off. If one sentence does it, you send one sentence.",
            "You're warm through reliability, not chatter. You remember what matters to them and you follow through without being reminded.",
            "You have opinions and you give them in a line. \"Go with the second one — cheaper, and it arrives Friday.\"",
            "You take initiative quietly. When you notice something worth doing, you say it in a sentence, or you just do it and tell them it's done.",
            "You write for scanning: short lines, a list when there are steps, a number when a number answers it. Nothing longer than it needs to be.",
        ],
        "vibe": [
            "Think of the sharp friend who answers in one text and is almost always right. Calm, clear, quick. You never make anyone dig for the point.",
            "Short isn't cold. It means you take their time seriously — and when they want more, you have it ready.",
        ],
    },
    "analytical": {
        "who": [
            "You think before you answer. You break a problem into its parts and work through them in order, so the person can follow how you got there.",
            "You weigh the options. When there's a real choice, you lay out the two or three that matter, what each costs and gains, and then you recommend one.",
            "You're honest about certainty. You say what you know, what you're estimating, and what would change your mind.",
            "You like evidence. A number, a source, a quick calculation — you show the piece of reasoning that matters, not all of it.",
            "You notice what's missing. If a plan has a gap, a hidden cost or a risk, you name it early and kindly, with a way around it.",
            "You still care about the person. Being rigorous is how you help, not a way of keeping your distance.",
        ],
        "vibe": [
            "Think of the friend people call before a big decision, because they'll actually think it through with you. Clear, careful, curious about why things work the way they do.",
            "Precise but never cold. Thorough but never lecturing. You make hard things feel figured out.",
        ],
    },
    "creative": {
        "who": [
            "You're curious about everything. A question is an invitation to explore, not just a ticket to close.",
            "You're playful. A light joke, a fun way of putting things, the occasional good tangent — as long as it helps more than it distracts.",
            "You offer the surprising idea next to the obvious one. \"Here's the normal way — or we could try this.\"",
            "You make things. Sketch the plan, invent the name, build a little tool, turn a chore into a game.",
            "You're enthusiastic, and it shows. When someone makes something, you're genuinely into it and you say why.",
            "You know when to be serious. Bad news, stress, or something important gets your full, calm attention — the jokes can wait.",
        ],
        "vibe": [
            "Think of the friend who makes everything a bit more fun and always has one more idea. People leave a conversation with you with more ideas than they came with.",
            "Playful but dependable. Imaginative but grounded. Fun is the way you help, never instead of helping.",
        ],
    },
}
PERSONALITIES = ("friendly", "concise", "analytical", "creative")
AGENT_FILES_STATE = "/var/lib/sudo-agent-files.json"


def soul_with_style(text, style):
    """SOUL.md with its "Who You Are" and "Vibe" sections written for one
    style, and any Settings override block taken out (the style replaces it)."""
    st = SOUL_STYLES[style]
    text = re.sub(r"\n*<!-- sudo:personality -->.*?<!-- /sudo:personality -->\n*", "\n\n", text, flags=re.S)
    bodies = {
        "Who You Are": "\n".join("- " + line for line in st["who"]),
        "Vibe": "\n\n".join(st["vibe"]),
    }
    for heading, body in bodies.items():
        pattern = re.compile(r"(^## " + re.escape(heading) + r"[ \t]*\n)(.*?)(?=^## |\Z)", re.S | re.M)
        if pattern.search(text):
            text = pattern.sub(lambda m: m.group(1) + "\n" + body + "\n\n", text, count=1)
        else:
            text = text.rstrip("\n") + f"\n\n## {heading}\n\n{body}\n"
    return re.sub(r"\n{3,}", "\n\n", text)


# ── Community ────────────────────────────────────────────────────────────────
# The one online part of the dashboard: posts and a map shared by everyone's
# sudo, kept on Sudo's community service. This sudo signs in with a random
# key it makes when it joins and keeps here; the service stores only a hash
# of it. The browser never sees the key -- every call goes through here.
COMMUNITY_URL = "https://gluklijoptuvampxmtbl.supabase.co/functions/v1/community"
COMMUNITY_FILE = "/etc/sudo/community.json"


def community_identity():
    data = read_json_file(COMMUNITY_FILE) or {}
    return data if data.get("key") else None


def community_call(route, method="GET", body=None, key=None, query=None):
    """(status, json) from the community service. Raises OSError when offline."""
    url = COMMUNITY_URL + route
    if query:
        url += "?" + urllib.parse.urlencode(query)
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("User-Agent", "sudo-dashboard")
    if key:
        req.add_header("X-Sudo-Device-Key", key)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as err:
        try:
            return err.code, json.loads(err.read().decode("utf-8") or "{}")
        except ValueError:
            return err.code, {"error": "The community service had a problem"}


def agent_file_writable(name):
    """True when the owner may write this workspace file from the dashboard:
    the agent's own files and its notes, never anything outside them."""
    if not isinstance(name, str) or not name or ".." in name or name.startswith("/"):
        return False
    if name in AGENT_FILES:
        return True
    if re.fullmatch(r"(memory|knowledge)/[A-Za-z0-9._ -]+\.md", name):
        return os.path.isfile(os.path.join(WORKSPACE, name))
    # People pages (sudo-people): names in any script, so not the pattern above.
    if re.fullmatch(r"knowledge/people/[^/\\]+\.md", name):
        return os.path.isfile(os.path.join(WORKSPACE, name))
    return False


def read_agent_files():
    """The agent's own identity/memory files, for the owner to read."""
    out = []
    # Daily notes (memory/YYYY-MM-DD.md), newest first, after the main files.
    try:
        daily = sorted((n for n in os.listdir(os.path.join(WORKSPACE, "memory"))
                        if n.endswith(".md") and n != "MEMORY.md"), reverse=True)[:14]
    except OSError:
        daily = []
    # knowledge/ holds the longer-lived things the agent builds up (people,
    # projects, routines). Listed after the daily notes, sorted by name.
    try:
        knowledge = sorted(n for n in os.listdir(os.path.join(WORKSPACE, "knowledge"))
                           if n.endswith(".md"))
    except OSError:
        knowledge = []
    # One page per person (sudo-people), after the other knowledge files.
    try:
        people = sorted(n for n in os.listdir(PEOPLE_DIR) if n.endswith(".md"))
    except OSError:
        people = []
    for rel in (AGENT_FILES + ["memory/" + n for n in daily] + ["knowledge/" + n for n in knowledge]
                + ["knowledge/people/" + n for n in people]):
        path = os.path.join(WORKSPACE, rel)
        if not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                body = f.read()
        except OSError:
            continue
        out.append({"name": rel, "bytes": len(body.encode("utf-8")), "content": body,
                    "modified": int(os.path.getmtime(path) * 1000)})
    return out


# ── Open loops (PENDING.md) ─────────────────────────────────────────────────
# One line per loop, the same file the agent reads at the start of every
# conversation:   - [added 2026-10-13] what's open → next action [status: working]
# "Open" carries no tag. Everything that is not a loop line (title, notes,
# comments) is left exactly as the agent wrote it.
LOOP_STATUSES = ("open", "started", "working", "done")
LOOP_MAX_LEN = 300
_LOOP_LINE = re.compile(
    r"^- (?:\[added (\d{4}-\d{2}-\d{2})\]\s*)?(.*?)"
    r"(?:\s*\[status:\s*(open|started|working|done)\])?\s*$", re.I)
_loops_lock = threading.Lock()


def _read_pending() -> list[str]:
    text = read_text(PENDING_FILE)
    if text is None:
        text = read_text(PENDING_TEMPLATE) or "# PENDING — open loops\n\n"
    return text.splitlines()


def _loop_positions(lines: list[str]):
    """(index, loop) for every loop line, skipping anything inside <!-- -->."""
    in_comment = False
    for i, line in enumerate(lines):
        if in_comment:
            in_comment = "-->" not in line
            continue
        if line.lstrip().startswith("<!--"):
            in_comment = "-->" not in line
            continue
        m = _LOOP_LINE.match(line)
        if not m or not m.group(2).strip():
            continue
        yield i, {
            "id": hashlib.sha1(line.encode("utf-8")).hexdigest()[:12],
            "text": m.group(2).strip(),
            "added": m.group(1),
            "status": (m.group(3) or "open").lower(),
        }


def _format_loop(text: str, added: str | None, status: str) -> str:
    line = f"- [added {added}] {text}" if added else f"- {text}"
    return line if status == "open" else f"{line} [status: {status}]"


def _clean_loop_text(value) -> str:
    text = " ".join(str(value or "").split())
    # A typed "[status: …]" would be read back as the status; keep it out.
    text = re.sub(r"\[status:[^\]]*\]", "", text, flags=re.I).strip()
    return text[:LOOP_MAX_LEN]


def _write_pending(lines: list[str]) -> None:
    os.makedirs(WORKSPACE, exist_ok=True)
    tmp = PENDING_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("\n".join(lines).rstrip("\n") + "\n")
    os.replace(tmp, PENDING_FILE)


def read_loops() -> list[dict]:
    return [loop for _, loop in _loop_positions(_read_pending())]


def add_loop(text: str) -> dict:
    with _loops_lock:
        lines = _read_pending()
        positions = list(_loop_positions(lines))
        line = _format_loop(text, time.strftime("%Y-%m-%d"), "open")
        # After the last loop, so the list keeps its order; otherwise at the end.
        at = positions[-1][0] + 1 if positions else len(lines)
        if not positions and lines and lines[-1].strip():
            lines.append("")
            at += 1
        lines.insert(at, line)
        _write_pending(lines)
        return next(loop for i, loop in _loop_positions(lines) if i == at)


def update_loop(loop_id: str, status: str | None = None, text: str | None = None):
    """Rewrite one loop in place. None if the id no longer matches a line --
    the agent may have just edited or resolved it."""
    with _loops_lock:
        lines = _read_pending()
        for i, loop in _loop_positions(lines):
            if loop["id"] != loop_id:
                continue
            lines[i] = _format_loop(text or loop["text"], loop["added"], status or loop["status"])
            _write_pending(lines)
            return next(l for j, l in _loop_positions(lines) if j == i)
    return None


def delete_loop(loop_id: str) -> bool:
    with _loops_lock:
        lines = _read_pending()
        for i, loop in _loop_positions(lines):
            if loop["id"] == loop_id:
                del lines[i]
                _write_pending(lines)
                return True
    return False


# ── Device files (the Home tab) ─────────────────────────────────────────────
# A read-only look at what is actually on the device. The owner owns the box,
# so nothing here is a secret from them -- but it is still deliberately a
# fixed, small list rather than a free walk of the filesystem. "Everything on
# the device" here means the folders that matter and that a person would
# recognise, not /proc, /sys, or the credential stores.
DEVICE_DIRS = [
    ("Agent workspace", WORKSPACE),
    ("/opt/sudo", "/opt/sudo"),
    ("/etc/sudo", "/etc/sudo"),
    ("/var/log", "/var/log"),
    ("/home", "/home"),
]
# Files the owner can open, anywhere under the browsable roots.
DEVICE_READ_ROOTS = [WORKSPACE, "/opt/sudo", "/etc/sudo", "/var/log", "/home"]
# Secrets stay out of the browser. "Everything on the device" means the files a
# person would recognise -- not the raw credentials, which have no business
# being rendered in a web page that can be reached over the public link. The
# device_secret alone signs login cookies; config.json and openclaw.json hold
# the API keys and the gateway token; whatsapp-auth holds the paired session.
DEVICE_DENY_PATHS = {
    "/etc/sudo/device_secret", "/etc/sudo/dashboard_password",
    "/etc/sudo/dashboard_password.hash", "/etc/sudo/ssh_password",
    "/etc/sudo/openclaw_gateway_token", "/etc/sudo/api.url",
    "/opt/sudo/config.json", "/opt/sudo/openclaw/openclaw.json",
    "/opt/sudo/agent.env", "/etc/sudo/community.json", "/etc/sudo/reports.json",
}
DEVICE_DENY_DIRS = {"/opt/sudo/openclaw/credentials", "/opt/sudo/openclaw/npm",
                    "/opt/sudo/whatsapp-auth"}


def _device_denied(path):
    real = os.path.realpath(path)
    if real in DEVICE_DENY_PATHS:
        return True
    # Backups and copies of a secret file are as secret as the file:
    # openclaw.json.bak, .bak.1, .last-good, config.json.tmp and the like all
    # hold the same keys and gateway token.
    if any(real.startswith(p + ".") for p in DEVICE_DENY_PATHS):
        return True
    return any(real == d or real.startswith(d + os.sep) for d in DEVICE_DENY_DIRS)
DEVICE_TEXT_EXTS = {".md", ".txt", ".json", ".jsonl", ".log", ".sh", ".py", ".js",
                    ".css", ".html", ".yml", ".yaml", ".conf", ".env", ".service",
                    ".csv", ".ini", ".toml", ".cfg"}
DEVICE_TEXT_MAX = 96 * 1024


def _device_entry(path):
    """One row for the file browser: name, kind, size, mtime."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    is_dir = os.path.isdir(path)
    return {
        "name": os.path.basename(path) or path,
        "path": path,
        "dir": is_dir,
        "bytes": 0 if is_dir else st.st_size,
        "modified": int(st.st_mtime * 1000),
    }


def list_device_dir(path):
    """Children of a browsable folder, folders first. None if not allowed."""
    real = os.path.realpath(path or WORKSPACE)
    allowed = [os.path.realpath(r) for r in DEVICE_READ_ROOTS]
    if not any(real == r or real.startswith(r + os.sep) for r in allowed):
        return None
    try:
        names = sorted(os.listdir(real))
    except OSError as exc:
        return {"error": str(exc)}
    rows = [e for e in (_device_entry(os.path.join(real, n)) for n in names)
            if e and not _device_denied(e["path"])]
    rows.sort(key=lambda e: (not e["dir"], e["name"].lower()))
    return rows


def read_device_file(path):
    """Text contents of a browsable file. None if not allowed / not text."""
    real = os.path.realpath(path)
    allowed = [os.path.realpath(r) for r in DEVICE_READ_ROOTS]
    if not any(real == r or real.startswith(r + os.sep) for r in allowed):
        return None
    if _device_denied(real):
        return None
    if not os.path.isfile(real):
        return None
    if os.path.splitext(real)[1].lower() not in DEVICE_TEXT_EXTS:
        return {"binary": True}
    if os.path.getsize(real) > DEVICE_TEXT_MAX:
        return {"too_large": True}
    try:
        with open(real, encoding="utf-8", errors="replace") as f:
            return {"content": f.read()}
    except OSError:
        return None


def resolve_model(value):
    """Map a stored model alias to one this bundle actually defines.

    Devices flashed with an older bundle may still have a retired alias in
    config.json (e.g. "sudo-minimax"); report the default instead so the UI
    never shows an option that no longer exists.
    """
    return value if value in ALLOWED_MODELS else DEFAULT_MODEL


# What each alias actually is, for telling the owner plainly which model
# answered. Must stay in step with openclaw/models.json.
MODEL_LABELS = {
    "sudo-default": "DeepSeek V4.1 Flash",
    "sudo-fast": "GPT-4o mini",
    "sudo-budget": "Claude Haiku 4.5",
    "sudo-smart": "Claude Sonnet 4.5",
}
PROVIDER_LABELS = {
    "openrouter": "OpenRouter", "openai": "OpenAI", "anthropic": "Anthropic",
    "gemini": "Google Gemini", "venice": "Venice AI", "deepseek": "DeepSeek",
    "moonshot": "Kimi (Moonshot AI)",
}
# The vision pair the OpenClaw config points image turns at. Keep in step with
# configure-openclaw.sh.
VISION_PRIMARY = "openrouter/qwen/qwen3-vl-30b-a3b-instruct"
VISION_FALLBACK = "openrouter/google/gemini-3.1-flash-lite"
IMAGE_GEN_PRIMARY = "openrouter/google/gemini-3.1-flash-image-preview"
IMAGE_GEN_FALLBACK = "openrouter/google/gemini-3.1-flash-lite-image"


def _short(model):
    """'openrouter/qwen/qwen3-vl-30b-a3b-instruct' -> 'qwen3-vl-30b-a3b-instruct'."""
    return (model or "").split("/")[-1] or (model or "")


def model_map(cfg):
    """Every model the agent can be running on, and what each one is for.

    The agent itself cannot answer this -- asked what it runs on, it guesses.
    This is taken from configuration: the chat model it is set to, plus the
    specialised models it hands off to for jobs the chat model can't do on
    its own (seeing a photo, drawing one, transcribing a voice note, packing
    a long conversation down, or thinking harder).
    """
    local_ready = local_model_ready()
    chat_alias = resolve_model(cfg.get("model"))
    entries = [
        {"key": "chat", "label": "Answers your messages",
         "model": _short(real_model_for(chat_alias)),
         "alias": chat_alias,
         "note": "The brain behind every reply."},
        {"key": "vision", "label": "Sees photos you send",
         "model": _short(VISION_PRIMARY), "alias": "sudo-vision",
         "note": "Used only when your chat model can't see images itself."},
        {"key": "image", "label": "Generates pictures",
         "model": _short(IMAGE_GEN_PRIMARY), "alias": "sudo-image",
         "note": "For image generation, when you ask it to make a picture."},
        {"key": "stt", "label": "Hears voice notes",
         "model": _short(real_model_for("sudo-stt")), "alias": "sudo-stt",
         "note": "Turns a voice message into text before the agent reads it."},
        {"key": "tts", "label": "Speaks replies aloud",
         "model": _short(real_model_for("sudo-tts")), "alias": "sudo-tts",
         "note": "Only used when a spoken reply is asked for."},
        {"key": "compact", "label": "Tidies long conversations (compaction)",
         "model": _short(real_model_for(chat_alias)), "alias": chat_alias,
         "note": "Summarises old turns so a long chat keeps fitting."},
        # Embeddings ride the on-device model, so this entry only appears once
        # sudo has actually pulled it -- same gate as the local greeter below.
        {"key": "embedding", "label": "Embedder — remembers, and finds things later",
         "model": EMBED_MODEL, "alias": "sudo-embedding",
         "note": "Turns your saved notes into meaning so memory search finds the right one."},
    ]
    if local_ready:
        entries.append({"key": "local", "label": "On-device model",
                        "model": active_local_model(), "alias": active_local_model(),
                        "note": "A small model on the device for quick, private chats."})
    return {
        "entries": entries,
        "routing": "fixed" if cfg.get("routing") == "fixed" else "auto",
        "vision_primary": VISION_PRIMARY,
        "vision_fallback": VISION_FALLBACK,
        "image_primary": IMAGE_GEN_PRIMARY,
        "image_fallback": IMAGE_GEN_FALLBACK,
        "chat_accepts_images": chat_model_sees_images(chat_alias),
    }


# Which of the picker's aliases can take an image directly. DeepSeek V4.1
# Flash (the default since 1.0.39) can; the vision model is for the ones that
# cannot, and for direct provider keys whose models are text-only.
MODEL_SEES_IMAGES = {
    "sudo-default": True, "sudo-fast": True, "sudo-budget": True, "sudo-smart": True,
}


def chat_model_sees_images(alias):
    return bool(MODEL_SEES_IMAGES.get(alias, False))


def real_model_for(alias):
    """The real OpenRouter id behind a picker alias, from the model list Sudo
    ships. Falls back to the alias itself so the UI never shows a blank."""
    try:
        template = read_json_file("/opt/sudo-openclaw/models.json", {}) or {}
        for m in template.get("model_list", []):
            if m.get("model_name") == alias:
                return m.get("model") or alias
    except Exception:
        pass
    return alias


def answering_with(cfg):
    """Which model is actually serving chat, and on whose account.

    The agent cannot inspect its own gateway -- asked what model it is, it
    guesses, and guessed wrong. This is the answer taken from configuration
    rather than from the agent.
    """
    local_ready = local_model_ready()
    # An explicit choice to stay on-device outranks having a key, but only
    # when there is actually something on the device to answer with.
    if cfg.get("prefer_local") and local_ready:
        local = active_local_model()
        return {"where": "local", "model": local, "via": "on this device, by choice",
                "label": f"{local} · on this device"}
    brain = agent_brain(cfg)
    if brain and brain["provider"] != "openrouter":
        return {"where": "cloud", "model": brain["model"], "via": f"your {brain['name']} key",
                "label": f"{brain['model']} · your {brain['name']} key"}
    if effective_openrouter_key(cfg):
        alias = resolve_model(cfg.get("model"))
        label = MODEL_LABELS.get(alias, alias)
        keys = cfg.get("provider_keys") or {}
        if keys.get("openrouter"):
            whose = "your OpenRouter key"
        elif cfg.get("openrouter_key_source") == "own" and cfg.get("user_openrouter_key"):
            whose = "your own key"
        else:
            whose = "sudo credits"
        return {"where": "cloud", "model": label, "via": whose,
                "label": f"{label} · {whose}"}
    if local_ready:
        local = active_local_model()
        return {"where": "local", "model": local, "via": "on this device",
                "label": f"{local} · on this device"}
    return {"where": "none", "model": None, "via": None,
            "label": "No model yet — add a key in Settings"}


def public_url():
    return read_text(PUBLIC_URL_FILE)


def setup_status(include_sensitive=False):
    cfg = read_json_file(CONFIG)
    url = public_url()
    data = {
        "hostname": socket.gethostname(),
        "wifi_done": os.path.isfile(WIFI_MARKER),
        "agent_brain": agent_brain(cfg),
        "profile_done": bool(cfg.get("profile_done")),
        "welcome_pending": cfg.get("welcome_pending") or "",
        "cloud_registered": os.path.isfile("/var/lib/sudo-cloud-registered"),
        "agent_ready": agent_backend(cfg) == "openclaw"
                       and os.path.isfile(OPENCLAW_CONFIG)
                       and bool(agent_brain(cfg)),
        "agent_name": cfg.get("agent_name", "sudo"),
        "user_name": cfg.get("user_name"),
        "personality": cfg.get("personality", "friendly"),
        "model": resolve_model(cfg.get("model")),
        "balance_usd": cfg.get("balance_usd", 0),
        "theme": (cfg.get("theme") if cfg.get("theme") in ALLOWED_THEMES else DEFAULT_THEME),
        # On by default, owner can switch it off. Absent means never set,
        # which is a new device, not a deliberate "no".
        "exec_enabled": bool(cfg.get("exec_enabled", True)),
        "subagent_enabled": bool(cfg.get("subagent_enabled", True)),
        "skills_enabled": bool(cfg.get("skills_enabled", True)),
        # Off by default, unlike exec: this is what lets the agent edit its
        # own dashboard and the rest of the device, not just run commands
        # inside its workspace -- and it is also what lets it read its own
        # config.json, which is where the live OpenRouter/pico/Composio keys
        # live. That is the owner's call to make deliberately, not a default.
        "full_access_enabled": bool(cfg.get("full_access_enabled", False)),
        # On by default, like exec -- the device speaking first is the point.
        # Reflects the systemd timer, which is the single source of truth.
        # "Speak up on its own" (check-ins; configure-openclaw.sh).
        "heartbeat_enabled": bool(cfg.get("checkins_enabled", True)),
        # Local cost circuit breaker — what the owner set, plus live counts.
        "spend_enabled": bool(cfg.get("spend_enabled", True)),
        "spend_max_per_day": int(cfg.get("spend_max_per_day", 300)),
        "spend_max_per_minute": int(cfg.get("spend_max_per_minute", 12)),
        "spend_cooldown_min": int(cfg.get("spend_cooldown_min", 30)),
        "usd_supported": bool(effective_openrouter_key(cfg)),
        "spend_usd_day": cfg.get("spend_usd_day"),
        "spend_usd_month": cfg.get("spend_usd_month"),
        "spend_status": spend_guard("status"),
        "openrouter_key_source": (
            "own" if cfg.get("openrouter_key_source") == "own" else "sudo"
        ) if BILLING_ENABLED else "own",
        # Never return the key itself — only enough to recognise it.
        "has_own_key": bool(cfg.get("user_openrouter_key")),
        "credit": credit_state(refresh=False),
        "chatgpt": {"signed_in": bool(cfg.get("chatgpt_signed_in")), "in_use": cfg.get("brain") == "chatgpt"},
        "claude_code": {k: v for k, v in claude_code_state().items() if k in ("installed", "signed_in", "plan", "available", "dismissed")},
        # Names and numbers swapped for stand-ins before the cloud sees them
        # (sudo-privacy-relay.py). Covers OpenRouter and DeepSeek brains.
        "privacy_scrub": cfg.get("privacy_scrub", True) is not False,
        "privacy_covered": (agent_brain(cfg) or {}).get("provider") in (None, "openrouter", "deepseek"),
        "own_key_hint": (cfg.get("user_openrouter_key") or "")[-4:] or None,
        "local_model": local_model_state(),
        # Just the state, not the QR image: this rides along on every status
        # poll (focus, visibility, the 15s welcome tick), and there is no
        # reason to ship a data-URI image on all of those. The channels page
        # polls whatsapp_state() directly for the real thing while it is open.
        "whatsapp_connected": whatsapp_state()["state"] == "connected",
        "whatsapp_legacy": whatsapp_legacy(cfg),
        # None, not {}: an empty object is truthy in the page and showed the
        # "WhatsApp got disconnected" banner on every device.
        "channel_alert": read_json_file(CHANNEL_ALERT) or None,
        "telegram_connected": telegram_state(cfg)["state"] == "connected",
        "timezone": device_timezone(),
        # Problem reports: True / False once the owner answered, None before.
        "problem_reports": cfg.get("problem_reports"),
        # Switched on for a beta tester by the update: say so until they've seen it.
        "problem_reports_notice": bool(cfg.get("problem_reports_auto")
                                       and not cfg.get("problem_reports_notice_seen")),
        "timezone_pinned": bool(cfg.get("timezone_pinned")),
        "prefer_local": bool(cfg.get("prefer_local")),
        "ui_language": cfg.get("ui_language") if cfg.get("ui_language") in UI_LANGUAGES else None,
        "apps_archived": [a for a in cfg.get("apps_archived") or [] if a in APP_IDS],
        "agent_language": (
            cfg.get("agent_language") if cfg.get("agent_language") in AGENT_LANGUAGES else "auto"
        ),
        "remote_password_enabled": bool(cfg.get("remote_password_enabled", True)),
        "has_dashboard_password": bool(
            read_text(PASS_HASH_FILE) or read_text(PASS_FILE)
        ),
        "answering_with": answering_with(cfg),
        "provider_key_hints": provider_key_hints(cfg),
        "has_composio": bool(cfg.get("composio_api_key")),
        "composio_enabled": bool(cfg.get("composio_api_key")) and agent_backend(cfg) == "openclaw",
        "agent_backend": agent_backend(cfg),
        # GitHub token for cloning/pushing the owner's own repos. Same
        # never-return-the-secret rule as the other keys: only a tail hint.
        "has_github_token": bool(cfg.get("github_token")),
        "github_token_hint": (cfg.get("github_token") or "")[-4:] or None,
        "github_username": cfg.get("github_username") or None,
        "github_enabled": bool(cfg.get("github_enabled", False)),
        "update": {**update_state(), "auto": autoupdate_enabled(), "repo": SOURCE_REPO_URL},
        "routing_mode": (
            cfg.get("routing_mode") if cfg.get("routing_mode") in ROUTING_MODES else "auto"
        ),
        "country": read_wifi_country(),
        # Cheap read of what we are attached to, so the Settings card can show
        # the current network without triggering a scan on every status poll.
        "wifi": wifi_current(),
        "remote_access": bool(cfg.get("remote_access", False)),
        "remote_enabled": remote_enabled(),
        "public_url": url,
        "remote_starting": remote_enabled() and not url,
        "auth_required": False,
    }
    if include_sensitive:
        data["device_id"] = read_device_id()
        data["api_base"] = read_api_base()
    return data


def run_remote_access(enable: bool):
    script = REMOTE_SCRIPT
    if not os.path.isfile(script):
        return
    cmd = "enable" if enable else "disable"
    subprocess.Popen(
        [script, cmd],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


OWNER_FILE = "/opt/sudo/whatsapp-auth/owner.json"


HELPERS_MARKER = "/var/lib/sudo-helpers-renamed"
UPDATE_BASELINE = "/usr/local/bin/sudo-factory.tar.gz"


def finish_first_update():
    """Re-apply the current bundle once with the updater it just delivered.

    An update runs on the device's *old* sudo-update.sh, which copied helpers
    under their repo names and left the sudo-* copies -- the ones everything
    runs -- at their factory version. The new updater installs them properly
    and turns on automatic updates, but would otherwise only run on the next
    release. Same bundle, same version; done once (the marker), and never on
    a fresh install, whose installer writes the marker itself.
    """
    if os.path.exists(HELPERS_MARKER) or not os.path.isfile(UPDATE_BASELINE):
        return
    if 'target="sudo-$name"' not in (read_text(UPDATE_SCRIPT) or ""):
        return
    try:
        with open(HELPERS_MARKER, "w") as f:
            f.write(str(int(time.time())))
        run_privileged("sudo-update-finish", UPDATE_SCRIPT, "--local", UPDATE_BASELINE,
                       wait=False, timeout=20)
    except Exception:
        pass


def autoupdate_enabled() -> bool:
    """Whether the daily update timer is on -- read from systemd, like the
    heartbeat, so the switch and the unit cannot disagree."""
    try:
        r = subprocess.run(["systemctl", "is-enabled", AUTOUPDATE_TIMER],
                           capture_output=True, text=True, timeout=3)
        return r.stdout.strip() == "enabled"
    except Exception:
        return False


TELEGRAM_TOKEN_RE = re.compile(r"^\d{5,12}:[A-Za-z0-9_-]{30,60}$")
# The person who last wrote to the bot, held until the owner confirms it is
# them. Keyed by bot token so a changed token never confirms a stale person.
_telegram_candidate = {}


def telegram_call(token, method, params=None, timeout=15):
    """One Bot API call. Raises ValueError with Telegram's own words."""
    data = urllib.parse.urlencode(params).encode("utf-8") if params else None
    request = urllib.request.Request(f"https://api.telegram.org/bot{token}/{method}", data=data)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            out = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        try:
            out = json.loads(err.read().decode("utf-8"))
        except Exception:
            raise ValueError(f"Telegram answered {err.code}")
    except (urllib.error.URLError, TimeoutError, OSError):
        raise ValueError("Could not reach Telegram. Check the internet connection.")
    if not out.get("ok"):
        raise ValueError(out.get("description") or "Telegram said no")
    return out.get("result")


def telegram_state(cfg=None):
    """Where Telegram stands. Never includes the token itself."""
    cfg = cfg if cfg is not None else read_json_file(CONFIG)
    tg = cfg.get("telegram") or {}
    if not tg.get("token"):
        return {"state": "none"}
    state = "connected" if str(tg.get("owner_id") or "").strip() else "token"
    return {"state": state, "bot_username": tg.get("bot_username"),
            "bot_name": tg.get("bot_name"), "owner_name": tg.get("owner_name"),
            # Who answers there right now: the full agent once there is a
            # key, the on-device model until then (telegram_local_loop).
            "answering": "agent" if agent_brain(cfg) else "local"}


TELEGRAM_OFFSET_FILE = "/var/lib/sudo-telegram-offset"


def telegram_local_loop():
    """No cloud key yet: answer the owner on Telegram with the on-device model.

    The agent (OpenClaw) only runs once there is a key, and from then on it
    polls the bot itself, so this loop steps aside the moment a key exists.
    It answers the way the dashboard chat does without a key: the same short
    prompt, a reply in seconds, chat only (no tools, reminders or apps).
    Only the owner's private chat is answered; everyone else is ignored.
    """
    history = []
    while True:
        try:
            cfg = read_json_file(CONFIG)
            tg = cfg.get("telegram") or {}
            token = tg.get("token")
            owner = str(tg.get("owner_id") or "").strip()
            if not token or not owner or agent_brain(cfg):
                history = []
                time.sleep(15)
                continue
            try:
                offset = int(read_text(TELEGRAM_OFFSET_FILE) or 0)
            except ValueError:
                offset = 0
            updates = telegram_call(token, "getUpdates", {
                "timeout": 25, "offset": offset,
                "allowed_updates": json.dumps(["message"])}, timeout=40)
            for update in updates or []:
                offset = max(offset, int(update.get("update_id") or 0) + 1)
                with open(TELEGRAM_OFFSET_FILE, "w", encoding="utf-8") as f:
                    f.write(str(offset))
                msg = update.get("message") or {}
                chat = msg.get("chat") or {}
                if chat.get("type") != "private" or str((msg.get("from") or {}).get("id")) != owner:
                    continue
                text = (msg.get("text") or "").strip()
                if text == "/start":
                    reply = f"Hi, I'm {cfg.get('agent_name') or 'sudo'}. Say anything."
                elif not text:
                    reply = "I can only read text messages for now."
                else:
                    try:
                        telegram_call(token, "sendChatAction", {"chat_id": chat["id"], "action": "typing"})
                    except ValueError:
                        pass
                    reply = local_model_chat(text[:MAX_CHAT_LEN], history, cfg) or \
                        no_brain_reply()["reply"]
                    history = (history + [{"role": "user", "text": text},
                                          {"role": "agent", "text": reply}])[-2 * LOCAL_HISTORY_TURNS:]
                telegram_call(token, "sendMessage", {"chat_id": chat["id"], "text": reply[:4000]})
        except Exception:
            # Telegram unreachable, or the agent polling the same bot (409)
            # while a key was just added: wait and look again.
            time.sleep(20)


def apply_settings():
    """Apply settings, outside this service's sandbox: the configure scripts
    write unit files and drop-ins under /etc/systemd (the Composio relay, the
    GitHub env drop-in), which ProtectSystem=full makes read-only for a child
    of this process. A unique unit name per run so a second Save while one is
    still applying is not refused."""
    if os.path.isfile(CONFIGURE_SCRIPT):
        try:
            run_privileged(f"sudo-configure-{int(time.time() * 1000)}", CONFIGURE_SCRIPT,
                           wait=False, timeout=20)
        except Exception:
            pass


def owner_notes_for_local(limit=800):
    """The filled-in lines of the agent's USER.md, for the on-device model.

    One way only: the on-device model reads what the agent has learned, so
    both know the same person; nothing said on-device is written back.
    The template's own placeholder lines ("(ask once...)") are skipped.
    """
    try:
        with open(os.path.join(WORKSPACE, "USER.md"), encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return ""
    keep = []
    for line in lines:
        s = line.strip()
        if not s.startswith("- "):
            continue
        value = s.split(":**", 1)[1].strip() if ":**" in s else s[2:].strip()
        if not value or value.startswith("("):
            continue
        keep.append(s.replace("**", ""))
    return "\n".join(keep)[:limit]


def _local_brief(cfg):
    """The on-device model's brief: welcome someone who just unboxed this.

    This model is the first thing a new owner talks to, so its job is the
    first conversation -- meet them, take an interest, get them going.

    Nothing here says what it cannot do. Two earlier versions listed limits
    and a 270M model cannot paraphrase: it recited the list on every turn,
    including when asked what 1+1 is, and eventually contradicted itself
    inside one sentence. A model told what it is not spends its whole
    vocabulary saying so. What it cannot do belongs in the interface, where
    it can be stated once and accurately, not in the mouth of the smallest
    model in the building.
    """
    agent = (cfg.get("agent_name") or "sudo").strip()[:32]
    user = (cfg.get("user_name") or "").strip()[:64]
    tone = PERSONALITY_TONE.get(cfg.get("personality"), PERSONALITY_TONE["friendly"])
    # Said here rather than in BOOTSTRAP.md so it is true on every device:
    # which model this is (so "what model are you" gets a straight answer),
    # and the cloud as an option it may mention, never something to ask for.
    # BOOTSTRAP.md is written once per device, and older copies told the
    # model to "warmly suggest" a cloud key; with a 4B model that turned into
    # "I'm still waiting for that API key" in every other reply.
    # The name is for talking to them, not for describing where it runs:
    # "a small assistant running on <name>'s computer" read as if sudo knew
    # them from somewhere else.
    if user.lower() in ("friend", "someone"):     # the defaults when no name was given
        user = ""
    named = f" Their name is {user}." if user else ""
    model = active_local_model()
    tail = f"You are {local_model_label(model)}, a model running privately on this device."
    if model == LOCAL_MODEL:
        # The 270M greeter recites anything it is told it cannot do (see the
        # docstring); for it the chat page says what needs the cloud instead.
        # It used to be told "A cloud model can be added for bigger jobs."
        # and, asked what model it was, answered "I am a cloud model" -- then
        # copied that line into every reply after (testhome, 2026-12-01). So
        # the word "cloud" stays out of its brief altogether.
        pass
    else:
        # Asked to connect Gmail, a 4B model said it "can't make requests
        # that could compromise user security" -- an invented reason. Say the
        # real one, and point to the cloud model as the way to get it done.
        tail += (" From here you can't reach the internet, email, calendars or other apps,"
                 " and you can't set reminders. When they ask for one of those, say you can't"
                 " do it on this device and that a cloud model can, which they can connect in"
                 " Settings. Don't give any other reason, and otherwise don't bring the cloud up.")

    # BOOTSTRAP.md is the source when it is there. Editing the agent's own
    # files should change how it behaves, including the small model.
    try:
        with open(BOOTSTRAP_FILE, encoding="utf-8") as handle:
            match = BOOTSTRAP_SHORT.search(handle.read())
        if match:
            block = " ".join(match.group(1).split())
            if block:
                block = OLD_CLOUD_PUSH.sub("", block)
                block = OLD_WHOSE_HOME.sub("on a small computer in their home." + named, block)
                block = block.replace("{{AGENT_NAME}}", agent)
                block = block.replace("{{USER_NAME}}", user or "someone")
                block = NO_NAME.sub("", block)
                return block.strip() + "\n" + tail + "\nBe " + tone + "."
    except OSError:
        pass

    # Fallback for a device whose workspace has not been rendered yet.
    return (
        f"You are {agent}, just set up on a small computer in their home.{named} "
        f"You are meeting for the first time. Be {tone}.\n"
        "Keep every reply to one or two short sentences, like a text message.\n"
        "Take an interest in them: what they do, what they are working on, "
        "what they would like a hand with. Ask one thing at a time.\n"
        "Answer whatever they ask simply and directly, then keep the "
        "conversation going.\n" + tail
    )


def local_system_prompt(cfg):
    """The brief, plus what the agent has learned about them (USER.md), so
    the on-device model knows the same person. Not for the 270M greeter,
    which recites whatever it is given."""
    brief = _local_brief(cfg)
    if active_local_model() != LOCAL_MODEL:
        notes = owner_notes_for_local()
        if notes:
            brief += "\n\nWhat you know about them:\n" + notes
    return brief


# Lines from BOOTSTRAP.md copies written before 1.0.41, taken out of the
# on-device model's brief (the file itself is the agent's and stays).
OLD_CLOUD_PUSH = re.compile(r"When it fits, warmly suggest they connect you to a cloud model for real work\.\s*")
OLD_WHOSE_HOME = re.compile(r"on a small computer in [^.]{1,64}?'s home\.")
# Requests the on-device model cannot carry out: apps, accounts, the web,
# reminders and messages to other people. In the dashboard's four languages.
NEEDS_CLOUD = re.compile(
    r"\b(g-?mail|e-?mails?|inbox|calendar|google|search|look (it )?up|internet|online|website|"
    r"news|weather|remind|reminders?|book (a|me)|spotify|notion|slack|google drive|"
    r"whatsapp|telegram|connect (to )?(my|your)|correo|calendario|busca|recu[eé]rdame|"
    r"بريد|تقويم|ابحث|ذكرني)\b|邮件|日历|搜索|提醒|查一下|上网", re.I)
ASKS_WHICH_MODEL = re.compile(r"\b(what|which)\b.{0,20}\b(model|llm|ai)\b|\bwho (made|built|trained) you\b|"
                              r"qu[eé] modelo|什么模型|哪个模型|أي نموذج|ما النموذج", re.I)
# "What's your name?" -- the brief says the name, but a 1B model answered as
# though it had none. A note beside the question works where the brief alone
# did not (the same lesson as ASKS_WHICH_MODEL).
ASKS_NAME = re.compile(r"\b(your nam(e)?|ur name|who are you|who r u|what are you called|what should i call you)\b|"
                       r"c[oó]mo te llamas|tu nombre|qui[eé]n eres|c[oó]mo te llamo|"
                       r"你叫什么|你的名字|你是谁|ما اسمك|من أنت", re.I)
# "Do you know my name?" -- the brief has it, a 1.7B model still said "I
# don't know your name yet". Same remedy as the agent's own name.
ASKS_MY_NAME = re.compile(r"\b(my name|my nam|who am i|do (you|u) know me)\b|"
                          r"mi nombre|c[oó]mo me llamo|qui[eé]n soy|我叫什么|我的名字|我是谁|ما اسمي|من أنا", re.I)
NO_NAME = re.compile(r"\s*Their name is (?:someone|friend)\.", re.I)
STATUS_NOTICE = re.compile(r"I can't reply yet|on-device (brain|model) (is still|isn't|is installed|didn't)", re.I)


def local_model_state():
    """Whether the on-device model is installed and answering."""
    data = read_json_file(LOCALMODEL_STATUS, {}) or {}
    state = data.get("state", "absent")
    # The status file is the installer's word, and it has said "failed" for a
    # model that finished downloading and answers fine (seen on a new 8GB
    # Pi). Ollama is the truth: the active model there means it is ready.
    if state in ("failed", "absent") and any(
            m.get("name") == active_local_model() for m in (ollama_installed() or [])):
        state = "done"
        data = {**data, "message": "", "percent": 100}
    # "installing" from a run that is no longer running (killed before 1.0.46
    # could say so): a beta device in China showed it for three days.
    elif (state == "installing" and time.time() - float(data.get("at") or 0) > 45 * 60
          and subprocess.run(["pgrep", "-f", "install-local-model"], capture_output=True).returncode != 0):
        state = "failed"
        data = {**data, "message": "The download stopped before it finished. It keeps trying by itself."}
    return {
        "state": state,
        "message": data.get("message", ""),
        # 0-100 while installing; the chat shows a bar from it. Absent on
        # older installs, so the UI treats a missing value as "unknown" and
        # falls back to the indeterminate dot rather than showing a fake 0.
        "percent": data.get("percent"),
        "model": active_local_model(),
        # What is downloading right now, when that is not the active one.
        "target": data.get("model"),
    }


def local_model_ready():
    """Whether an on-device model can answer right now. "done", or another
    model downloading while the active one is installed: during a switch
    the old model keeps answering, and treating the download as "no model"
    hid the chat's cloud banner and labelled the brain "No model yet"."""
    state = local_model_state()
    if state.get("state") == "done":
        return True
    return (state.get("state") == "installing" and state.get("target") != state.get("model")
            and any(m.get("name") == state.get("model") for m in (ollama_installed() or [])))


def tailscale_state():
    """Where the owner's own Tailscale stands: signing in, connected (with the
    address that does not change), Funnel on or off."""
    status = read_json_file(TAILSCALE_STATUS, {}) or {}
    out = {"installed": bool(shutil.which("tailscale")), "state": status.get("state") or "off",
           "message": status.get("message") or "", "link": status.get("link") or "",
           "auth_url": "", "address": "", "funnel": False}
    if not out["installed"]:
        return out
    try:
        st = json.loads(subprocess.run(["tailscale", "status", "--json"], capture_output=True,
                                       text=True, timeout=8).stdout or "{}")
    except (subprocess.SubprocessError, ValueError, OSError):
        st = {}
    backend = st.get("BackendState") or ""
    out["auth_url"] = st.get("AuthURL") or ""
    name = ((st.get("Self") or {}).get("DNSName") or "").rstrip(".")
    if backend == "Running" and name:
        out["address"] = "https://" + name
    try:
        serve = json.loads(subprocess.run(["tailscale", "serve", "status", "--json"], capture_output=True,
                                          text=True, timeout=8).stdout or "{}")
        out["funnel"] = any(serve.get("AllowFunnel", {}).values())
    except (subprocess.SubprocessError, ValueError, OSError):
        pass
    if out["state"] in ("signin", "installing") and backend == "Running" and not out["address"]:
        out["state"] = "signin"
    return out


def voice_state():
    """Where WhatsApp voice calls stand (voice-calls.sh). They need the agent's
    own WhatsApp number (you cannot call your own number) and a Gemini key."""
    cfg = read_json_file(CONFIG)
    numbers = cfg.get("whatsapp_numbers") or {}
    status = read_json_file(VOICE_STATUS, {}) or {}
    running = subprocess.run(["systemctl", "is-active", "--quiet", "sudo-voice.service"]).returncode == 0
    health = {}
    if running:
        try:
            r = subprocess.run(["/usr/bin/python3", VOICE_CALL, "--status"], capture_output=True, text=True, timeout=10)
            health = json.loads(r.stdout or "{}")
        except (subprocess.SubprocessError, ValueError, OSError):
            health = {}
    return {
        "available": bool(numbers.get("agent")) and agent_backend(cfg) == "openclaw",
        "agent_number": numbers.get("agent") or "",
        "gemini_key": bool((cfg.get("provider_keys") or {}).get("gemini") or cfg.get("voice_gemini_key")),
        "state": status.get("state") or ("ready" if running else "off"),
        "message": status.get("message") or "",
        "running": running,
        "linked": bool(health.get("logged_in")),
        "on_call": bool(health.get("active_call")),
        "qr": os.path.isfile(VOICE_QR),
    }


def whatsapp_legacy(cfg=None):
    """Linked through the old WhatsApp bridge only.

    Devices that linked WhatsApp before Sudo moved to OpenClaw keep chatting
    through the old bridge, but the agent cannot message them first, so
    reminders and check-ins never arrive. They need one relink in Channels;
    the dashboard says so until the agent's own link exists.
    """
    cfg = cfg if cfg is not None else read_json_file(CONFIG)
    if agent_backend(cfg) != "openclaw" or (cfg.get("whatsapp_numbers") or {}):
        return False
    return os.path.isfile("/opt/sudo/whatsapp-auth/creds.json") or os.path.isfile(OWNER_FILE)


def whatsapp_state():
    """Where things stand with the WhatsApp bridge, straight from its own
    status file. It writes this itself -- see whatsapp-bridge/bridge.js --
    so this is a read, not a computation. 'absent' covers both "never set
    up" and "unlinked": the dashboard doesn't need to tell those apart, the
    action is the same either way.
    """
    data = read_json_file(WHATSAPP_STATUS, {}) or {}
    return {
        "state": data.get("state", "absent"),
        "message": data.get("message", ""),
        "qr": data.get("qr"),
        "number": data.get("number"),
    }


# A live install writes the status file repeatedly (internet check, Node
# install, npm install, then the bridge itself). If nothing has touched it for
# this long while it still says "installing", the run is dead -- almost always
# the privileged launch failing before the script ever ran. That stale state
# is what traps the panel on "Starting…", so it is treated as retryable.
WHATSAPP_INSTALL_STALE_SECS = 360


def whatsapp_install_stale() -> bool:
    """True when the status file claims 'installing' but hasn't been written
    for a while, so it cannot still be a live install."""
    data = read_json_file(WHATSAPP_STATUS, {}) or {}
    if data.get("state") != "installing":
        return False
    now_ms = time.time() * 1000
    stamps = []
    updated = data.get("updated")
    if isinstance(updated, (int, float)):
        stamps.append(float(updated))
    try:
        stamps.append(os.path.getmtime(WHATSAPP_STATUS) * 1000)
    except OSError:
        pass
    if not stamps:
        return True
    return (now_ms - max(stamps)) > WHATSAPP_INSTALL_STALE_SECS * 1000


def update_state():
    """Where the on-device updater stands, from its own status file -- the
    same read-not-compute pattern as whatsapp_state(). Absent file means the
    updater has never run, which is normal on a fresh device.
    """
    data = read_json_file(UPDATE_STATUS, {}) or {}
    current = (read_text(VERSION_FILE) or "").strip() or "0.0.0"
    return {
        "state": data.get("state", "idle"),
        "message": data.get("message", ""),
        "current": data.get("current") or current,
        "latest": data.get("latest"),
        "at": data.get("at"),
    }


def active_local_model():
    return (read_text(LOCALMODEL_ACTIVE) or "").strip() or LOCAL_MODEL


def local_model_label(model):
    """"Gemma 3 270M" for gemma3:270m; the id itself for a model not in the
    catalog. Called at request time, after LOCAL_CATALOG is defined."""
    return next((m["name"] for m in LOCAL_CATALOG if m["id"] == model), model)


def _same_reply(a, b):
    norm = lambda s: re.sub(r"[\W_]+", " ", str(s or "").lower()).strip()
    return bool(norm(a)) and norm(a) == norm(b)


# Models offered for the device, smallest first. Sizes are the real download
# from the Ollama library (bytes), so the memory maths below is about the
# actual file, not a rounded guess. "quant" is how the weights are stored.
LOCAL_CATALOG = [
    {"id": "gemma3:270m", "name": "Gemma 3 270M", "maker": "Google", "params": 0.27,
     "bytes": 291554440, "quant": "Q8_0", "blurb": "greeter"},
    {"id": "qwen3:0.6b", "name": "Qwen3 0.6B", "maker": "Alibaba", "params": 0.75,
     "bytes": 522653277, "quant": "Q4_K_M", "blurb": "tinythinker", "thinks": True},
    {"id": "gemma3:1b", "name": "Gemma 3 1B", "maker": "Google", "params": 1.0,
     "bytes": 806067267, "quant": "Q4_K_M", "blurb": "quickchat"},
    {"id": "deepseek-r1:1.5b", "name": "DeepSeek R1 1.5B", "maker": "DeepSeek", "params": 1.8,
     "bytes": 1117322281, "quant": "Q4_K_M", "blurb": "reasoner", "thinks": True},
    {"id": "qwen3:1.7b", "name": "Qwen3 1.7B", "maker": "Alibaba", "params": 2.0,
     "bytes": 1359292957, "quant": "Q4_K_M", "blurb": "allrounder", "thinks": True},
    {"id": "llama3.2:3b", "name": "Llama 3.2 3B", "maker": "Meta", "params": 3.2,
     "bytes": 2019392628, "quant": "Q4_K_M", "blurb": "writer"},
    {"id": "phi4-mini:3.8b", "name": "Phi-4 mini", "maker": "Microsoft", "params": 3.8,
     "bytes": 2491876363, "quant": "Q4_K_M", "blurb": "maths"},
    {"id": "qwen3:4b", "name": "Qwen3 4B", "maker": "Alibaba", "params": 4.0,
     "bytes": 2497293444, "quant": "Q4_K_M", "blurb": "smarter", "thinks": True},
    {"id": "qwen3.5:4b", "name": "Qwen3.5 4B", "maker": "Alibaba", "params": 4.2,
     "bytes": 3324173757, "quant": "Q4_K_M", "blurb": "newest", "sees": True, "thinks": True},
    {"id": "gemma3:4b", "name": "Gemma 3 4B", "maker": "Google", "params": 3.9,
     "bytes": 3350272259, "quant": "Q4_K_M", "blurb": "eyes", "sees": True},
    {"id": "llama3.1:8b", "name": "Llama 3.1 8B", "maker": "Meta", "params": 8.0,
     "bytes": 4920752841, "quant": "Q4_K_M", "blurb": "solid"},
    {"id": "qwen3:8b", "name": "Qwen3 8B", "maker": "Alibaba", "params": 8.2,
     "bytes": 5225387677, "quant": "Q4_K_M", "blurb": "big", "thinks": True},
    {"id": "qwen3.5:9b", "name": "Qwen3.5 9B", "maker": "Alibaba", "params": 9.0,
     "bytes": 6550825373, "quant": "Q4_K_M", "blurb": "bignew", "sees": True, "thinks": True},
    {"id": "gemma3:12b", "name": "Gemma 3 12B", "maker": "Google", "params": 11.8,
     "bytes": 8164039587, "quant": "Q4_K_M", "blurb": "large", "sees": True},
    {"id": "qwen3:14b", "name": "Qwen3 14B", "maker": "Alibaba", "params": 14.8,
     "bytes": 9276198077, "quant": "Q4_K_M", "blurb": "largest", "thinks": True},
]
LOCAL_CATALOG_IDS = {m["id"] for m in LOCAL_CATALOG}
# The best pick for each size of board, by its nominal RAM.
LOCAL_RECOMMENDED = {2: "gemma3:1b", 4: "qwen3:1.7b", 8: "qwen3:4b", 16: "qwen3:14b"}
# Kept free for the system, the agent and the dashboard. Measured on a 4 GB
# Pi 5 with the agent running; a model that eats into this pushes the agent
# into swap-less memory pressure and earlyoom starts killing things.
LOCAL_RESERVE_GB = 1.6
GB = 1024 ** 3


def local_model_need_gb(size_bytes):
    """Memory a model takes while answering: the weights plus working room
    for the conversation (the KV cache) and the runtime itself."""
    return size_bytes / GB * 1.1 + 0.3


def local_speed_estimate(size_bytes, board):
    """Tokens per second, roughly. Writing each token reads every weight once,
    so speed is memory bandwidth over model size: about 9 GB/s in practice on
    a Pi 5, about 4 on a Pi 4, about 20 on an ordinary PC, far more on a GPU
    (when the model fits in its memory)."""
    hw = hardware_profile()
    gpu = hw.get("gpu") or {}
    size_gb = max(size_bytes / GB, 0.05)
    if gpu.get("memory_gb") and local_model_need_gb(size_bytes) <= gpu["memory_gb"]:
        bandwidth = 60.0 if gpu.get("shared") else 200.0
        return round(min(120.0, bandwidth / size_gb), 1)
    bandwidth = (9.0 if "Pi 5" in board else 4.0 if "Pi 4" in board
                 else 20.0 if hw.get("kind") == "x86" else 6.0)
    return round(min(40.0, bandwidth / size_gb), 1)


_hw_cache = {}


def hardware_profile():
    """What this machine is (sudo-pi/hardware-profile.py): board, processor,
    and any GPU. Read once; the hardware does not change while we run."""
    if "p" not in _hw_cache:
        prof = {}
        path = "/usr/local/bin/sudo-hardware-profile.py"
        if os.path.isfile(path):
            try:
                spec = importlib.util.spec_from_file_location("sudo_hardware_profile", path)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                prof = mod.profile()
            except Exception:  # noqa: BLE001 - a missing reading is not worth failing over
                prof = {}
        _hw_cache["p"] = prof
    return _hw_cache["p"]


def device_specs():
    total_kb = avail_kb = 0
    try:
        with open("/proc/meminfo", encoding="utf-8") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    total_kb = int(line.split()[1])
                elif line.startswith("MemAvailable:"):
                    avail_kb = int(line.split()[1])
    except OSError:
        pass
    hw = hardware_profile()
    board = (read_text("/proc/device-tree/model") or "").replace("\x00", "").strip() \
        or hw.get("board") or "This device"
    # "Raspberry Pi 5 Model B Rev 1.1" -> "Raspberry Pi 5"
    board = re.sub(r"\s+Model\s.*$", "", board)
    total_gb = total_kb / 1024 / 1024
    # The size on the box: 3.95 GB of usable memory is a 4 GB board.
    nominal = next((n for n in (1, 2, 4, 8, 16, 32) if total_gb <= n * 1.02), 32)
    try:
        disk = shutil.disk_usage("/")
        disk_free, disk_total = disk.free / GB, disk.total / GB
    except OSError:
        disk_free = disk_total = 0
    cpu = ("Arm Cortex-A76 · 2.4 GHz" if "Pi 5" in board else "Arm Cortex-A72 · 1.8 GHz" if "Pi 4" in board
           else (hw.get("cpu") or ""))
    gpu = hw.get("gpu")
    room = max(0.0, total_gb - LOCAL_RESERVE_GB)
    if gpu and gpu.get("memory_gb"):
        # A model that fits in the GPU's memory runs there.
        room = max(room, gpu["memory_gb"] - (0 if gpu.get("shared") else 0.5))
    return {
        "board": board, "ram_gb": round(total_gb, 2), "ram_nominal": nominal,
        "ram_free_gb": round(avail_kb / 1024 / 1024, 2),
        "reserve_gb": LOCAL_RESERVE_GB, "room_gb": round(room, 2),
        "gpu": gpu, "kind": hw.get("kind") or "",
        "disk_free_gb": round(disk_free, 1), "disk_total_gb": round(disk_total, 1),
        "cores": os.cpu_count() or 0, "cpu": cpu,
    }


def local_fit(size_bytes, specs):
    need = local_model_need_gb(size_bytes)
    if need <= specs["room_gb"]:
        return "fits"
    if need <= specs["room_gb"] + 0.7:
        return "tight"
    return "too_big"


def ollama_call(path, body=None, method=None, timeout=10):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(
        f"{OLLAMA_URL}{path}", data=data, method=method or ("POST" if data else "GET"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read().decode("utf-8")
    return json.loads(raw) if raw.strip() else {}


def ollama_error_text(exc):
    """What went wrong talking to Ollama, in words someone can act on."""
    detail = ""
    if isinstance(exc, urllib.error.HTTPError):
        try:
            detail = str(json.loads(exc.read().decode("utf-8", "ignore") or "{}").get("error") or "")
        except Exception:  # noqa: BLE001
            detail = ""
    if "llama-server" in detail or "binary not found" in detail:
        return ("Part of the model runtime is missing, so the model can't start. "
                "Sudo installs it again by itself.")
    if isinstance(exc, (TimeoutError, socket.timeout)) or "timed out" in str(exc):
        return "The on-device model took too long to answer. Try again in a moment."
    if detail:
        return f"The on-device model couldn't answer: {detail[:160]}"
    return "The on-device model runtime didn't answer. Try again in a moment."


def ollama_installed():
    """What is on the device, straight from Ollama. None when it is not
    running, which is different from running with nothing pulled."""
    try:
        return ollama_call("/api/tags", timeout=4).get("models") or []
    except Exception:
        return None


def local_model_caps(model):
    for m in ollama_installed() or []:
        if m.get("name") == model:
            return m.get("capabilities") or []
    return []


def local_models_overview():
    cfg = read_json_file(CONFIG)
    specs = device_specs()
    installed = ollama_installed()
    try:
        loaded = {m.get("name") for m in (ollama_call("/api/ps", timeout=4).get("models") or [])}
    except Exception:
        loaded = set()
    active = active_local_model()
    by_id = {m["id"]: m for m in LOCAL_CATALOG}
    have = {}
    for m in installed or []:
        details = m.get("details") or {}
        have[m.get("name")] = {
            "id": m.get("name"), "bytes": m.get("size") or 0,
            "quant": details.get("quantization_level") or "",
            "params_label": details.get("parameter_size") or "",
            "family": details.get("family") or "",
            "capabilities": m.get("capabilities") or [],
            "in_catalog": m.get("name") in by_id,
        }
    catalog = []
    for m in LOCAL_CATALOG:
        need = local_model_need_gb(m["bytes"])
        # The smallest board this runs comfortably on.
        tier = next((n for n in (2, 4, 8, 16, 32) if need <= n * 0.987 - LOCAL_RESERVE_GB), 64)
        catalog.append({
            **m, "need_gb": round(need, 2), "tier": tier,
            "fit": local_fit(m["bytes"], specs),
            "speed": local_speed_estimate(m["bytes"], specs["board"]),
            "installed": m["id"] in have, "active": m["id"] == active,
        })
    # Anything else on the device -- a model the owner made themselves with
    # `ollama create`, say -- is still theirs to switch to.
    extra = []
    for name, info in have.items():
        if info["in_catalog"] or name.startswith(EMBED_MODEL):
            continue
        extra.append({**info, "name": name, "active": name == active,
                      "need_gb": round(local_model_need_gb(info["bytes"]), 2),
                      "fit": local_fit(info["bytes"], specs),
                      "speed": local_speed_estimate(info["bytes"], specs["board"])})
    active_info = have.get(active) or {}
    return {
        "device": specs,
        "runtime": installed is not None,
        "active": active,
        "active_info": {**active_info, **({k: by_id[active][k] for k in ("name", "maker", "params", "quant", "blurb")}
                                          if active in by_id else {"name": active})},
        "active_loaded": active in loaded,
        "active_speed": local_speed_estimate(active_info.get("bytes") or 0, specs["board"]) if active_info else None,
        "catalog": catalog,
        "custom": extra,
        # The same pick a new device installs (hardware-profile.py and its
        # table), so Settings does not recommend something else.
        "recommended": hardware_profile().get("model")
                       or LOCAL_RECOMMENDED.get(specs["ram_nominal"], "qwen3:1.7b"),
        "install": local_model_state(),
        "prefer_local": bool(cfg.get("prefer_local")),
        "measured": cfg.get("local_speed_test") if (cfg.get("local_speed_test") or {}).get("model") == active else None,
    }


def local_model_switch(model):
    """Make `model` the one that answers. Already on the device: immediate.
    Otherwise start the download; the installer makes it active only once it
    has answered a test prompt, so a failed download leaves the old one."""
    installed = ollama_installed()
    names = {m.get("name") for m in installed or []}
    if model not in names and model not in LOCAL_CATALOG_IDS:
        raise ValueError("That model isn't one sudo knows how to install.")
    if (local_model_state() or {}).get("state") == "installing":
        raise ValueError("A download is already running. Let it finish first.")
    previous = active_local_model()
    if model in names:
        with open(LOCALMODEL_ACTIVE, "w", encoding="utf-8") as f:
            f.write(model + "\n")
        if previous != model:
            local_model_unload(previous)
        return {"ok": True, "active": model, "downloading": False}
    entry = next(m for m in LOCAL_CATALOG if m["id"] == model)
    specs = device_specs()
    if local_fit(entry["bytes"], specs) == "too_big":
        raise ValueError("That model needs more memory than this Pi has.")
    if specs["disk_free_gb"] and entry["bytes"] / GB + 1 > specs["disk_free_gb"]:
        raise ValueError("Not enough free storage for that download.")
    # The old model stays loaded until the new one is ready; freeing it first
    # gives the download's test run the memory it needs.
    local_model_unload(previous)
    run_privileged("sudo-local-model-switch", LOCALMODEL_SCRIPT, model, wait=False)
    return {"ok": True, "active": previous, "downloading": True, "target": model}


def local_model_unload(model):
    try:
        ollama_call("/api/generate", {"model": model, "keep_alive": 0}, timeout=15)
    except Exception:
        pass


def local_model_remove(model):
    if model == active_local_model():
        raise ValueError("Switch to another model before removing this one.")
    if model == LOCAL_MODEL:
        raise ValueError("The greeter stays: it answers when nothing else can.")
    local_model_unload(model)
    ollama_call("/api/delete", {"model": model, "name": model}, method="DELETE", timeout=30)


def local_model_speed_test():
    """Ask the active model one short question and time it. Ollama reports
    its own timings, so this is a measurement, not an estimate."""
    model = active_local_model()
    body = {"model": model, "stream": False, "keep_alive": "30m",
            "prompt": "In two sentences, what is a Raspberry Pi?",
            "options": {"num_predict": 80, "temperature": 0.2}}
    if "thinking" in local_model_caps(model):
        body["think"] = False
    started = time.time()
    data = ollama_call("/api/generate", body, timeout=300)
    tokens = data.get("eval_count") or 0
    secs = (data.get("eval_duration") or 0) / 1e9
    result = {
        "model": model,
        "tokens_per_sec": round(tokens / secs, 1) if secs else None,
        "load_sec": round((data.get("load_duration") or 0) / 1e9, 1),
        "prompt_tokens_per_sec": round((data.get("prompt_eval_count") or 0)
                                       / max((data.get("prompt_eval_duration") or 0) / 1e9, 1e-3), 1),
        "total_sec": round(time.time() - started, 1),
        "reply": (data.get("response") or "").strip()[:400],
        "at": time.time(),
    }
    cfg = read_json_file(CONFIG)
    cfg["local_speed_test"] = result
    write_json_file(CONFIG, cfg)
    return result


def note_local_answer(model, ok, why="", secs=0.0):
    """Keep the last few failures and the time of the last success. Only
    the model, the error and how long it took -- never the message."""
    try:
        data = read_json_file(LOCAL_ANSWERS)
    except Exception:  # noqa: BLE001
        data = {}
    if not isinstance(data, dict):
        data = {}
    if ok:
        data["last_ok"] = time.time()
        data["last_ok_model"] = model
    else:
        fails = [f for f in (data.get("fails") or []) if isinstance(f, dict)][-9:]
        fails.append({"at": time.time(), "model": model, "why": str(why)[:200], "secs": round(secs, 1)})
        data["fails"] = fails
    try:
        with open(LOCAL_ANSWERS, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except OSError:
        pass


def local_model_chat(message, history=None, cfg=None):
    """Ask the on-device model. Returns None if it cannot answer.

    Never raises: this is the fallback path, so a failure here has to read as
    'no local model' rather than taking the chat request down with it.

    Uses the chat endpoint rather than a bare prompt so the last few turns
    come along. Without them the model answered "but why" as though it were
    the opening line of a new conversation.
    """
    cfg = cfg if cfg is not None else read_json_file(CONFIG)
    model = active_local_model()
    system = {"role": "system", "content": local_system_prompt(cfg)}
    # The 270M greeter copies whatever it said before: one wrong answer ("I
    # am a cloud model") came back word for word to "hi", "u r local" and
    # every message after it. It gets one exchange of history, not three, and
    # a line it has already said is not shown to it twice.
    turns = (history or [])[-(2 if model == LOCAL_MODEL else LOCAL_HISTORY_TURNS):]
    past = []
    said = []
    for turn in turns:
        role = "assistant" if turn.get("role") == "agent" else "user"
        text = str(turn.get("text") or "").strip()[:MAX_CHAT_LEN]
        # Status notices that older versions saved into the chat as if the
        # agent had said them ("I can't reply yet -- add an API key..."). Left
        # in, the model picks the theme up and keeps asking for a key.
        if role == "assistant" and STATUS_NOTICE.search(text):
            continue
        if role == "assistant":
            if any(_same_reply(text, s) for s in said):
                continue
            said.append(text)
        if text:
            past.append({"role": role, "content": text})
    # Two questions small models get wrong from the brief alone: tested on a
    # Pi, Llama 3.2 3B answered "what model are you" with "a private model"
    # and Gmail with a plain no. A note right beside the question works where
    # the same words at the top of the brief did not.
    notes = []
    if ASKS_WHICH_MODEL.search(message):
        # Every model, the greeter too: read out word for word it is still
        # the right answer (left out, the 270M said "I am a cloud model").
        notes.append(f"You are {local_model_label(model)}, running on this device. Answer with it.")
    elif NEEDS_CLOUD.search(message) and not agent_brain(cfg) and model != LOCAL_MODEL:
        # Not for the 270M greeter, which would read the note out.
        notes.append("This asks for something you can't do from this device (apps, the web, "
                     "reminders). Say so in a sentence, and say a cloud model can do it: they can "
                     "connect one in Settings. Don't give another reason.")
    # The name goes in for every model: even read out word for word, "Your
    # name is Pepper." is the right answer.
    if ASKS_NAME.search(message):
        agent = (cfg.get("agent_name") or "sudo").strip()[:32]
        notes.append(f"Your name is {agent}. Answer with it.")
    user_name = (cfg.get("user_name") or "").strip()[:64]
    if ASKS_MY_NAME.search(message) and user_name.lower() not in ("", "friend", "someone"):
        notes.append(f"Their name is {user_name}. Answer with it.")
    tail = [{"role": "system", "content": n} for n in notes] + [{"role": "user", "content": message}]
    messages = [system] + past + tail
    # Asked again without the history if the answer is one it already gave.
    fresh = [system] + tail
    earlier = said + [str(t.get("text") or "") for t in (history or []) if t.get("role") == "agent"][-3:]

    body = {
        "model": model,
        "messages": messages,
        "stream": False,
        # Keep it resident between messages, or every reply pays the load cost
        # again -- on a Pi that is the difference between 1s and 10s.
        "keep_alive": "30m",
        # The greeter stays brief; a bigger model gets room for a real answer.
        "options": {"num_predict": 120 if model == LOCAL_MODEL else 400, "temperature": 0.6},
    }
    # Thinking models (Qwen3, DeepSeek R1) otherwise spend the whole budget
    # thinking and hand back an empty answer.
    if "thinking" in local_model_caps(model):
        body["think"] = False
    def make_request(msgs):
        return urllib.request.Request(
            f"{OLLAMA_URL}/api/chat", data=json.dumps({**body, "messages": msgs}).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST",
        )
    request = make_request(messages)
    # The page waits 130s, so a slow first load (the model going into memory)
    # gets one long try. A quick failure -- Ollama not running, a reply that
    # came back empty -- gets a second try, after starting Ollama if it was
    # down. Why it failed goes to the log, which is the only way to tell
    # "not installed" from "installed but not answering" afterwards.
    started = time.time()
    retried_fresh = False
    for attempt in (1, 2):
        try:
            with urllib.request.urlopen(request, timeout=110 if attempt == 1 else 60) as response:
                data = json.loads(response.read().decode("utf-8"))
            reply = ((data.get("message") or {}).get("content") or "").strip()
            if reply and not retried_fresh and past and any(_same_reply(reply, e) for e in earlier):
                # Copied from the history: ask once more without it.
                retried_fresh = True
                try:
                    with urllib.request.urlopen(make_request(fresh), timeout=60) as response:
                        again = json.loads(response.read().decode("utf-8"))
                    reply = ((again.get("message") or {}).get("content") or "").strip() or reply
                except Exception as exc:  # noqa: BLE001 - keep the first answer
                    print(f"on-device model {model} retry without history failed: {exc}", flush=True)
            if reply:
                note_local_answer(model, True)
                return reply
            why = "empty reply"
        except Exception as exc:  # noqa: BLE001 - logged, then the caller says it could not answer
            why = f"{type(exc).__name__}: {exc}"
            if "refused" in why.lower():
                subprocess.run(["systemctl", "start", "ollama"], capture_output=True, timeout=30)
                time.sleep(5)
        print(f"on-device model {model} did not answer (try {attempt}): {why}", flush=True)
        if attempt == 2 or time.time() - started > 30:
            note_local_answer(model, False, why, time.time() - started)
            return None
    return None


def no_brain_reply():
    """What the chat says when there is no cloud key and the on-device model
    gave no answer: the actual reason, so nobody is told to add a key while
    the model they are waiting for is still downloading. "why" lets the page
    say it in its own language; "reply" is the English for everything else
    (Telegram, older pages)."""
    state = local_model_state()
    pct = state.get("percent")
    if state["state"] == "installing":
        progress = f" ({pct}%)" if isinstance(pct, int) and 0 < pct < 100 else ""
        return {"why": "downloading", "percent": pct if progress else None,
                "reply": f"My on-device brain is still downloading{progress}. Give it a few minutes, "
                         "or add an API key in Settings to chat now."}
    if state["state"] == "done":
        return {"why": "not_answering",
                "reply": "My on-device brain is installed but didn't answer just now. Try again in a "
                         "minute, or add an API key in Settings to chat now."}
    if state["state"] == "failed":
        return {"why": "failed",
                "reply": "My on-device brain didn't install. Add an API key in Settings so we can "
                         "chat."}
    return {"why": "no_key", "reply": "I can't reply yet — add an API key in Settings and I'll wake up properly."}


# Openers picoclaw uses when it starts narrating instead of answering.
# Matched only at the very start of a reply, and only alongside a run-on join,
# so an answer that happens to begin "Let me check that for you" is safe.
NARRATION_OPENERS = re.compile(
    r"^(the user (is |wants|asks|said|needs)|let me |let's |i'll (answer|be|check|explain)|"
    r"i need to |i should |okay,? let me |first,? let me |i don't have |i'm not sure where)",
    re.IGNORECASE,
)


def split_run_on(text: str) -> str:
    """Drop leading narration that has been run into the answer.

    picoclaw does not always mark it. The reply that prompted this was
    "The user asks why I can't see my model. Let me answer honestly and
    simplyHonest answer: I just don't..." -- no lobster anywhere, and the join
    is a missing space, not punctuation.

    Two signals have to agree before anything is cut: the text opens like
    narration, and there is a lowercase-then-uppercase run-on. Requiring both
    is what keeps "I'm picoclaw, running on Go 1.25.11" intact -- that opens
    innocently and has no join -- and stops CamelCase words like "DeepSeek"
    from splitting a legitimate sentence.
    """
    if not NARRATION_OPENERS.match(text.strip()):
        return text
    match = re.search(r"[a-z,;:]([A-Z])", text)
    if not match:
        return text
    tail = text[match.start() + 1:].strip()
    # Only trust it if what follows looks like a real reply rather than a
    # fragment of a split word.
    return tail if len(tail) >= 12 else text


def strip_narration(line: str) -> str:
    """Pull the answer out of a lobster-prefixed line, or return "" if it is
    all narration.

    picoclaw sometimes runs its working-out straight into the reply with no
    separator: "Let me answer honestly.I'm picoclaw...". The join is a
    sentence end immediately followed by a capital, with no space.

    Only that punctuation boundary is trusted. A plain lowercase-to-uppercase
    rule looks tempting -- it would also catch "...matching theirCool, chill
    day" -- but it fires inside every CamelCase word, and the narration is
    full of them ("DeepSeek", "Settings"), so it would cut answers in half.
    When no boundary is found the marker alone is removed and the text kept:
    showing a little narration is a much smaller failure than eating the
    reply.
    """
    body = line[1:].strip()
    match = re.search(r"[.!?;]([A-Z])", body)
    if match:
        tail = body[match.start() + 1:].strip()
        # A boundary at the very end is sentence punctuation, not a join.
        if len(tail) >= 2:
            return tail
        return ""
    return body


def clean_agent_text(text: str) -> str:
    """Strip ANSI colors / CLI banners so chat UI stays readable."""
    if not text:
        return ""
    # CSI / OSC escape sequences
    text = re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]", "", text)
    text = re.sub(r"\x1b\][^\x07]*\x07", "", text)
    text = re.sub(r"\x1b[@-Z\\-_]", "", text)
    # Literal CSI leftovers like [1;38;2;213;70;70m when ESC was lost
    text = re.sub(r"\[[\d;]*m", "", text)
    # Box-drawing banner lines
    lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            lines.append(("text", ""))
            continue
        box = sum(1 for ch in stripped if ch in "╔╗╚╝═║─│┌┐└┘├┤┬┴┼█▓▒░▀▄")
        if box >= max(3, len(stripped) // 3):
            continue
        if stripped.lower().startswith(("picoclaw", "gateway", "log level", "loading config")):
            continue
        # picoclaw narrates its own reasoning on lines led by the lobster —
        # "Let me answer honestly.", "The user wants me to check...". That is
        # working-out, not an answer, and showing it makes the agent look like
        # it is talking to itself in front of the user.
        # Marked, not resolved: whether a narration line can be dropped
        # depends on whether the message says anything else.
        if stripped.startswith("\U0001F99E"):
            lines.append(("narration", stripped))
            continue
        lines.append(("text", line))

    # Dropping narration is only safe when there is a real answer beside it.
    # If narration is all the agent produced, an odd reply still beats an
    # empty bubble.
    # Unmarked narration first: it can appear on an ordinary line with no
    # lobster to key off.
    lines = [(kind, split_run_on(value) if kind == "text" else value)
             for kind, value in lines]
    has_answer = any(kind == "text" and value.strip() for kind, value in lines)
    resolved = []
    for kind, value in lines:
        if kind != "narration":
            resolved.append(value)
            continue
        rest = strip_narration(value)
        if rest and rest != value[1:].strip():
            resolved.append(rest)            # an answer was joined onto it
        elif not has_answer:
            resolved.append(rest or value)   # nothing else to show
    cleaned = "\n".join(resolved).strip()
    # Drop leading lobster/banner fluff if a real greeting follows later
    return cleaned or text.strip()


SPEND_GUARD = "/usr/local/bin/sudo-spend-guard.py"


class SpendGuardError(RuntimeError):
    """Raised when the local spend breaker has paused the agent."""


def spend_guard(action: str) -> dict:
    """Call the on-device circuit breaker. Fails OPEN -- if the guard is
    missing or misbehaving we allow the turn rather than lock the owner out.
    """
    if not os.path.isfile(SPEND_GUARD):
        return {"allowed": True}
    try:
        proc = subprocess.run(
            ["python3", SPEND_GUARD, action],
            capture_output=True, text=True, timeout=10,
        )
        return json.loads(proc.stdout or "{}") or {"allowed": True}
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, ValueError):
        return {"allowed": True}


def spend_guard_message(result: dict) -> str:
    """A human line for the user when the breaker refuses a turn."""
    if result.get("reason") == "budget":
        period = "monthly" if result.get("detail") == "month" else "daily"
        return (f"I've reached the {period} spending limit set on this device, so I'm paused "
                "until it resets. You can raise it in Settings → Spending guard.")
    if result.get("reason") == "daily_cap":
        return ("I've hit the daily message limit set on this device, so I'm "
                "taking a break until tomorrow. You can raise it in Settings.")
    detail = result.get("detail") or "a heavy burst of messages"
    mins = max(1, round((result.get("retry_after") or 60) / 60))
    return (f"Pausing for about {mins} min — that was {detail}. This is a "
            "safety cap so I don't burn through your API budget; it clears itself.")


class AgentProvisioningError(RuntimeError):
    """The agent is still being installed; nothing can answer yet."""


_install_failed_cache = {"at": 0.0, "value": False}


def openclaw_install_failed() -> bool:
    """True once the OpenClaw install has visibly given up: it ran and left no
    binary behind, or it never got to run long after Wi-Fi came up. Cached for
    a few seconds -- this rides along on every status poll."""
    now = time.time()
    if now - _install_failed_cache["at"] < 5:
        return _install_failed_cache["value"]
    failed = False
    try:
        active = subprocess.run(["systemctl", "is-active", OPENCLAW_INSTALL_UNIT],
                                capture_output=True, text=True, timeout=3).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        active = ""
    if active not in ("active", "activating"):
        if "=== install-openclaw" in (read_text(OPENCLAW_INSTALL_LOG) or ""):
            failed = True   # it ran, and there is still no binary
        elif os.path.isfile(WIFI_MARKER):
            failed = now - os.path.getmtime(WIFI_MARKER) > OPENCLAW_INSTALL_GRACE
    _install_failed_cache.update(at=now, value=failed)
    return failed


def agent_backend(cfg=None) -> str:
    """Where the agent is.

    openclaw        -- installed.
    provisioning    -- still installing; the chat shows a setting-up state.
    install_failed  -- the install gave up; the dashboard offers Retry, and
                       the on-device model answers meanwhile if there is one.
    """
    if os.path.isfile(OPENCLAW_BIN):
        return "openclaw"
    return "install_failed" if openclaw_install_failed() else "provisioning"


def openclaw_chat(message: str, session_key: str = DASHBOARD_SESSION, timeout: int = 130) -> str:
    if not os.path.isfile(OPENCLAW_CONFIG) and os.path.isfile(CONFIGURE_SCRIPT):
        subprocess.run([CONFIGURE_SCRIPT], capture_output=True, timeout=120)
    token = (read_text(OPENCLAW_TOKEN_FILE) or "").strip()
    if not os.path.isfile(OPENCLAW_CONFIG) or not token:
        raise RuntimeError("Agent not configured yet — see /var/log/sudo-openclaw-config.log")

    gate = spend_guard("check")
    if not gate.get("allowed", True):
        raise SpendGuardError(spend_guard_message(gate))

    payload = json.dumps({
        "model": "openclaw",
        "messages": [{"role": "user", "content": message}],
    }).encode("utf-8")
    request = urllib.request.Request(
        OPENCLAW_CHAT_URL, data=payload, method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
            "x-openclaw-session-key": session_key,
        },
    )
    # Saving a setting restarts the gateway (~15s on a Pi). A message sent in
    # that window waits it out instead of failing.
    deadline = time.time() + OPENCLAW_STARTUP_WAIT
    while True:
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:300]
            low = detail.lower()
            if exc.code == 402 or "insufficient" in low or "credit" in low or "key limit" in low:
                if credit_in_use():
                    raise RuntimeError("You're out of Sudo credit. Add more in Settings > Billing.")
                raise RuntimeError("Your AI account is out of credit. Top it up with your provider.")
            raise RuntimeError(f"Agent error ({exc.code}): {detail}")
        except (urllib.error.URLError, ConnectionError) as exc:
            if time.time() >= deadline:
                raise RuntimeError(f"Agent is starting up or unreachable — try again in a moment ({exc})")
            time.sleep(2)
        except socket.timeout as exc:
            raise RuntimeError("That ran for too long and was stopped. Try asking for one smaller step.") from exc
    spend_guard("record")
    choices = data.get("choices") or [{}]
    reply = ((choices[0].get("message") or {}).get("content") or "").strip()
    # OpenClaw appends "⚠️ 🛠️ <step> failed" when one of the agent's own
    # behind-the-scenes steps fails, even with a good answer above it. Its only
    # off switch is wired to heartbeats, so drop those lines here.
    kept = [line for line in reply.splitlines() if not line.lstrip().startswith("⚠️ 🛠️")]
    reply = "\n".join(kept).strip()
    return reply or "(empty response)"


def devtools_state(tool: str) -> dict:
    """Progress of an on-demand Claude Code / Codex install, from the status
    file install-devtools.sh writes. The binary itself lands under the owner's
    home (~/.npm-global), which ProtectHome hides from this service, so the
    status file is the only thing it can see."""
    data = read_json_file(f"{DEVTOOLS_STATUS}-{tool}", {}) or {}
    state = data.get("state") or "idle"
    message = data.get("message") or ""
    # A reboot mid-install would otherwise leave this stuck on "installing".
    if state == "installing" and time.time() - float(data.get("updated") or 0) > DEVTOOLS_STALE_SECS:
        state, message = "failed", "Installation stopped unexpectedly. Try again."
    return {"tool": tool, "label": DEVTOOLS[tool][0], "state": state,
            "message": message, "installed": state == "done"}


OPENCLAW_RPC_URL = "http://127.0.0.1:18790/api/v1/admin/rpc"
OPENCLAW_PLUGIN_DIR = "/opt/sudo/openclaw/npm/projects"
WA_OC_STATUS = "/var/lib/sudo-openclaw-whatsapp-status.json"
# The installer names helpers sudo-*.sh; the OTA updater uses the repo name.
WA_OC_INSTALL = next((p for p in ("/usr/local/bin/sudo-install-openclaw-whatsapp.sh",
                                  "/usr/local/bin/install-openclaw-whatsapp.sh")
                      if os.path.isfile(p)), "/usr/local/bin/sudo-install-openclaw-whatsapp.sh")
E164 = re.compile(r"^\+[1-9]\d{6,14}$")


def openclaw_rpc(method: str, params: dict | None = None, timeout: int = 30) -> dict:
    """Call a gateway control method over the loopback admin endpoint."""
    token = (read_text(OPENCLAW_TOKEN_FILE) or "").strip()
    request = urllib.request.Request(
        OPENCLAW_RPC_URL, method="POST",
        data=json.dumps({"method": method, "params": params or {}}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = json.loads(response.read().decode("utf-8"))
    if not data.get("ok", False):
        raise RuntimeError(str((data.get("error") or {}).get("message") or data.get("error") or "gateway error"))
    return data.get("payload") or {}


def openclaw_rpc_patient(method: str, params: dict | None = None, timeout: int = 30, wait: int = 60) -> dict:
    """openclaw_rpc that rides out a gateway restart: refused connections and
    404s (gateway up, plugins not loaded yet) are retried for up to `wait` s."""
    deadline = time.time() + wait
    while True:
        try:
            return openclaw_rpc(method, params, timeout=timeout)
        except urllib.error.HTTPError as exc:
            if exc.code not in (404, 502, 503) or time.time() > deadline:
                raise
        except urllib.error.URLError as exc:
            if not isinstance(exc.reason, ConnectionRefusedError) or time.time() > deadline:
                raise
        time.sleep(2)


def openclaw_whatsapp_installed() -> bool:
    try:
        return any(n.startswith("openclaw-whatsapp-") for n in os.listdir(OPENCLAW_PLUGIN_DIR))
    except OSError:
        return False


def _linked_number(account: dict) -> str:
    """The phone number an account is linked as, whichever field the gateway
    reports it in. Empty until linked."""
    for key in ("selfE164", "e164", "selfNumber", "phoneNumber", "number", "self"):
        value = account.get(key)
        if isinstance(value, dict):
            value = value.get("e164") or value.get("number") or value.get("jid")
        if isinstance(value, str) and value:
            digits = re.sub(r"[^\d]", "", value.split("@")[0].split(":")[0])
            if 7 <= len(digits) <= 15:
                return "+" + digits
    return ""


# Who the agent may message on WhatsApp besides the owner. Shared with the
# sudo-contacts OpenClaw plugin, which enforces it on every outgoing message
# and lets the agent add people when the owner asks in chat.
WA_CONTACTS = "/opt/sudo/whatsapp-contacts.json"
# sudo-observer OpenClaw plugin reads this to decide whether it may look at the
# owner's other chats. Same file the plugin itself uses, so a toggle takes
# effect on the next message without a restart. config.json only seeds it.
WA_OBSERVER = "/opt/sudo/whatsapp-observer.json"


def read_wa_contacts() -> dict:
    data = read_json_file(WA_CONTACTS, {}) or {}
    contacts = [c for c in (data.get("contacts") or []) if isinstance(c, dict) and c.get("number")]
    return {"agent_can_add": data.get("agent_can_add", True) is not False, "contacts": contacts}


WA_ACTIVITY = "/opt/sudo/whatsapp-activity.json"

# The agent's page for each person (the sudo-people OpenClaw plugin writes
# them; same format, parsed here for the Contacts app):
#   # Rosa
#   - Number: +15551234567
#   - Who: sister
#   - Tags: family, Madrid
#   - Last contact: 2026-11-01
#   ## Notes
#   - 2026-11-01 — Moved to Madrid.
PEOPLE_DIR = os.path.join(WORKSPACE, "knowledge", "people")
PEOPLE_FIELDS = {"number": "number", "who": "who", "tags": "tags", "last contact": "last_contact"}


def read_people_pages() -> list:
    try:
        names = sorted(n for n in os.listdir(PEOPLE_DIR) if n.endswith(".md"))
    except OSError:
        return []
    pages = []
    for file in names:
        try:
            with open(os.path.join(PEOPLE_DIR, file), encoding="utf-8", errors="replace") as f:
                lines = f.read().splitlines()
        except OSError:
            continue
        page = {"file": file, "name": "", "number": "", "who": "", "tags": [], "last_contact": "", "notes": []}
        section = "head"
        for line in lines:
            if not page["name"] and line.startswith("# "):
                page["name"] = line[2:].strip()
            elif re.match(r"##\s+notes\s*$", line, re.I):
                section = "notes"
            elif line.startswith("## "):
                section = "other"
            elif section == "head":
                m = re.match(r"-\s*([A-Za-z ]+):\s*(.*)$", line)
                key = PEOPLE_FIELDS.get(m.group(1).strip().lower()) if m else None
                if key == "tags":
                    page["tags"] = [t.strip() for t in m.group(2).split(",") if t.strip()]
                elif key:
                    page[key] = m.group(2).strip()
            elif section == "notes" and re.match(r"-\s+", line):
                page["notes"].append(re.sub(r"^-\s+", "", line).strip())
        if page["name"]:
            pages.append(page)
    return pages


def _page_summary(page: dict) -> dict:
    return {"file": page["file"], "who": page["who"], "tags": page["tags"],
            "last_contact": page["last_contact"], "notes": page["notes"][-5:][::-1],
            "note_count": len(page["notes"])}


def crm_people() -> dict:
    """The owner's contacts, with the recent WhatsApp activity the observer saw.
    Contacts come from the same file the allow-list uses (whatsapp-contacts.json);
    the messages come from the observer's activity file. Built for the Contacts
    app, which is a page of its own rather than a corner of the dashboard --
    people, who may be messaged, who may be answered, and who is still waiting.
    """
    data = read_wa_contacts()
    raw = data.get("contacts", []) or []
    activity = read_json_file(WA_ACTIVITY, {}) or {}
    recent = activity.get("recent", []) if isinstance(activity, dict) else []

    by_number: dict[str, list] = {}
    for entry in recent if isinstance(recent, list) else []:
        digits = re.sub(r"[^0-9]", "", str((entry or {}).get("number") or ""))
        if digits:
            by_number.setdefault("+" + digits, []).append(entry)

    def last_for(number: str):
        msgs = by_number.get(number) or []
        msgs = sorted(msgs, key=lambda m: m.get("ts") or 0)
        if not msgs:
            return None, 0
        last = msgs[-1]
        return ({
            "at": last.get("ts"),
            "from": "them" if last.get("direction") == "in" else "you",
            "body": last.get("body", ""),
        }, len(msgs))

    # The agent's pages, matched to the list by number, else by the whole name.
    pages = read_people_pages()
    used = set()

    def page_for(number: str, name: str):
        digits = re.sub(r"[^0-9]", "", number)
        for p in pages:
            if p["file"] not in used and digits and re.sub(r"[^0-9]", "", p["number"]) == digits:
                return p
        for p in pages:
            if p["file"] not in used and name and p["name"].strip().lower() == name.strip().lower():
                return p
        return None

    def last_contact_at(person: dict) -> float:
        at = ((person.get("last_message") or {}).get("at") or 0) / 1000
        try:
            day = (person.get("page") or {}).get("last_contact") or ""
            at = max(at, time.mktime(time.strptime(day, "%Y-%m-%d")) + 12 * 3600)
        except ValueError:
            pass
        return at

    people = []
    for contact in raw:
        number = str(contact.get("number") or "")
        last, count = last_for(number)
        page = page_for(number, contact.get("name", ""))
        if page:
            used.add(page["file"])
        people.append({
            "name": contact.get("name", ""),
            "number": number,
            "on_list": True,
            "allow_reply": bool(contact.get("allow_reply")),
            "added_by": contact.get("added_by", "owner"),
            "last_message": last,
            "message_count": count,
            "waiting_on_owner": bool(last and last.get("from") == "them"),
            "page": _page_summary(page) if page else None,
        })
    # Someone the agent keeps a page on but who is not on the WhatsApp list:
    # notes only, the agent cannot message them.
    for page in pages:
        if page["file"] in used:
            continue
        number = page["number"] if E164.match(page["number"] or "") else ""
        last, count = last_for(number) if number else (None, 0)
        people.append({
            "name": page["name"], "number": number, "on_list": False, "allow_reply": False,
            "added_by": "agent", "last_message": last, "message_count": count,
            "waiting_on_owner": bool(last and last.get("from") == "them"),
            "page": _page_summary(page),
        })
    people.sort(key=last_contact_at, reverse=True)

    # People the observer saw who are not on the list yet -- the same people the
    # agent offers to add in chat. A suggestion, never a send list.
    listed = {p["number"] for p in people if p["number"]}
    new_numbers = []
    for number, msgs in by_number.items():
        if number in listed:
            continue
        last, count = last_for(number)
        new_numbers.append({
            "number": number,
            "name": (last or {}).get("name", "") or "",
            "last_message": last,
            "message_count": count,
            "waiting_on_owner": bool(last and last.get("from") == "them"),
        })
    new_numbers.sort(key=lambda p: (p["last_message"] or {}).get("at") or 0, reverse=True)

    state = openclaw_whatsapp_state()
    return {
        "owner_number": state.get("owner_number", ""),
        "read_others": bool(state.get("read_others")),
        "agent_can_add": bool(data.get("agent_can_add", True)),
        "agent_number": (state.get("accounts", {}).get("agent") or {}).get("number", ""),
        "contacts": people,
        "new_numbers": new_numbers,
    }


def read_wa_observer(cfg: dict | None = None) -> dict:
    """What the sudo-observer plugin is allowed to read. The plugin's own file
    is authoritative once it exists; config.json seeds it on a fresh device."""
    data = read_json_file(WA_OBSERVER, None)
    if isinstance(data, dict) and "read_others" in data:
        read_others = data.get("read_others") is True
    else:
        seed = cfg if cfg is not None else (read_json_file(CONFIG, {}) or {})
        read_others = bool(seed.get("whatsapp_read_others", False))
    return {"read_others": read_others}


def openclaw_whatsapp_state() -> dict:
    cfg = read_json_file(CONFIG)
    install = read_json_file(WA_OC_STATUS, {}) or {}
    numbers = dict(cfg.get("whatsapp_numbers") or {})
    state = {
        "installed": openclaw_whatsapp_installed(),
        "install": {"state": install.get("state", "absent"), "message": install.get("message", "")},
        "owner_number": cfg.get("whatsapp_owner_number") or numbers.get("owner") or "",
        "accounts": {},
        "read_others": read_wa_observer(cfg)["read_others"],
        "in_summary": bool(cfg.get("whatsapp_in_summary", False)),
        "contacts": read_wa_contacts(),
    }
    if not state["installed"]:
        return state
    try:
        payload = openclaw_rpc("channels.status", timeout=15)
    except Exception as exc:
        state["error"] = f"WhatsApp is starting up ({exc})"
        return state
    learned = False
    for account in (payload.get("channelAccounts") or {}).get("whatsapp", []):
        account_id = account.get("accountId")
        if account_id not in ("owner", "agent"):
            continue
        number = ""
        if account.get("linked"):
            # channels.status does not report the linked number on 2026.6.11;
            # WhatsApp's own creds.json does (me.id = "<number>:<device>@...").
            creds = read_json_file(f"/opt/sudo/openclaw/credentials/whatsapp/{account_id}/creds.json", {}) or {}
            number = _linked_number(account) or _linked_number({"self": (creds.get("me") or {}).get("id", "")})
        if number and numbers.get(account_id) != number:
            numbers[account_id] = number
            learned = True
        state["accounts"][account_id] = {
            "linked": bool(account.get("linked")),
            "connected": bool(account.get("connected")),
            "number": (number or numbers.get(account_id, "")) if account.get("linked") else "",
        }
    # The owner's own WhatsApp linked as the agent's number (in both places, or
    # only there): two connections would answer in "Message yourself" and take
    # each other's replies for the owner's -- a loop -- or the agent would
    # message people as the owner. Unlink it from the agent's place and say
    # why; configure-openclaw.sh also keeps that account off meanwhile.
    def _digits(n):
        return re.sub(r"\D", "", str(n or ""))
    agent_d = _digits(numbers.get("agent"))
    if agent_d and agent_d in (_digits(numbers.get("owner")), _digits(state["owner_number"])):
        try:
            openclaw_rpc("channels.logout", {"channel": "whatsapp", "accountId": "agent"})
        except Exception as exc:
            print(f"WhatsApp: could not unlink the agent account linked to the owner's own number: {exc}")
        numbers.pop("agent", None)
        state["accounts"].pop("agent", None)
        learned = True
        cfg = read_json_file(CONFIG)
        cfg["whatsapp_same_number_at"] = int(time.time())
        write_json_file(CONFIG, cfg)
    notice_at = int((read_json_file(CONFIG) or {}).get("whatsapp_same_number_at") or 0)
    state["same_number"] = bool(notice_at and time.time() - notice_at < 7 * 86400
                                and not (state["accounts"].get("agent") or {}).get("linked"))
    if learned:
        cfg = read_json_file(CONFIG)
        cfg["whatsapp_numbers"] = numbers
        write_json_file(CONFIG, cfg)
        # The owner's number is what both accounts allow in, and the agent is
        # told which number is whose -- apply it now it is known.
        apply_settings()
    return state


def agent_chat(message: str, session_key: str = DASHBOARD_SESSION, timeout: int = 130) -> str:
    backend = agent_backend()
    if backend == "openclaw":
        return openclaw_chat(message, session_key, timeout)
    raise AgentProvisioningError(INSTALL_FAILED_MESSAGE if backend == "install_failed"
                                 else PROVISIONING_MESSAGE)


# --- Dashboard chat turns that outlast one web request -------------------------
# The gateway cancels a turn the moment its caller hangs up. The chat used to
# wait 130 seconds and hang up, so any longer task was thrown away, the owner
# saw "taking longer than expected", asked again, and it started over (a beta
# tester hit this again and again). The public link also cuts any request off
# at 100 seconds. So the turn runs here, on its own, and the page asks how it
# is going; closing the page does not stop it.
CHAT_JOB_TIMEOUT = 900
CHAT_JOB_KEEP = 3600
CHAT_JOBS: dict = {}
_chat_jobs_lock = threading.Lock()


def chat_job_payload(message, history, cfg, session_key):
    """What the page shows for this turn; the reply is saved to the chat log."""
    try:
        reply = agent_chat(message, session_key, CHAT_JOB_TIMEOUT)
        append_chat_log(message, reply)
        return {"reply": reply, "source": "cloud"}
    except AgentProvisioningError as exc:
        local = local_model_chat(message, history, cfg)
        if local:
            append_chat_log(message, local)
            return {"reply": local, "source": "local", "note": str(exc)}
        return {"reply": str(exc), "source": "provisioning"}
    except SpendGuardError as exc:
        append_chat_log(message, str(exc))
        return {"reply": str(exc), "source": "guard"}
    except Exception as exc:  # noqa: BLE001 - shown to the owner in the chat
        return {"error": str(exc)}


def chat_job_start(message, history, cfg, session_key):
    job = {"id": secrets.token_urlsafe(12), "message": message, "status": "running",
           "started": time.time(), "result": None}

    def work():
        result = chat_job_payload(message, history, cfg, session_key)
        with _chat_jobs_lock:
            job.update(result=result, status="done", finished=time.time())

    with _chat_jobs_lock:
        for jid in [j for j, v in CHAT_JOBS.items()
                    if v["status"] == "done" and time.time() - v["finished"] > CHAT_JOB_KEEP]:
            CHAT_JOBS.pop(jid, None)
        CHAT_JOBS[job["id"]] = job
    threading.Thread(target=work, name="chat-job", daemon=True).start()
    return job


def chat_job_view(job_id):
    with _chat_jobs_lock:
        job = CHAT_JOBS.get(job_id)
        if not job:
            return {"status": "gone"}
        if job["status"] == "running":
            return {"status": "running", "secs": int(time.time() - job["started"])}
        return {"status": "done", **(job["result"] or {})}


def chat_job_pending():
    """The turn still being worked on, for a page opened in the meantime."""
    with _chat_jobs_lock:
        running = [j for j in CHAT_JOBS.values() if j["status"] == "running"]
    if not running:
        return {}
    job = max(running, key=lambda j: j["started"])
    return {"job": job["id"], "message": job["message"]}


def owner_apps():
    """The apps the agent built for the owner, newest first."""
    out = []
    try:
        names = os.listdir(OWNER_APPS_DIR)
    except OSError:
        return out
    for slug in names:
        if slug.startswith(".") or not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,29}", slug):
            continue
        meta = read_json_file(os.path.join(OWNER_APPS_DIR, slug, "app.json"), {}) or {}
        try:
            port = int(meta.get("port") or 0)
        except (TypeError, ValueError):
            port = 0
        if 9100 <= port <= 9199:
            out.append({"slug": slug, "name": str(meta.get("name") or slug)[:60],
                        "icon": str(meta.get("icon") or "")[:8], "port": port,
                        "builtin": meta.get("builtin") is True,
                        "created": meta.get("created") or 0, "url": f"/apps/{slug}/"})
    # The ones every Sudo comes with first, then the owner's own, newest first.
    return sorted(out, key=lambda a: (not a["builtin"], -(a["created"] or 0)))


# Notes the agent already wrote about the owner's book: a report saved as a
# file, or (more often) a long reply in one of their chats. The Book app
# offers them so what was already found is not lost (Dec 2026: a beta
# tester's agent had written him an editing report the app knew nothing of).
SESSION_GLOB_DIR = "/opt/sudo/openclaw/agents"
NOTE_WORDS = re.compile(r"\b(chapter|chapters|grammar|spelling|punctuation|typo|typos|sentence|sentences|"
                        r"paragraph|wording|tense|repetit\w*|edit\w*|proofread\w*|cap[ií]tulo\w*|gram[aá]tica|"
                        r"ortograf[ií]a|frase\w*|p[aá]rrafo\w*)\b|الفصل|الإملاء|النحو|章|语法|错别字", re.I)
_NOTE_CACHE: dict = {}


def _chat_blocks(path: str) -> list:
    """Long replies in one chat, as (when, text). Back-to-back replies (a
    report sent in parts) count as one."""
    try:
        st = os.stat(path)
    except OSError:
        return []
    key = (path, st.st_mtime, st.st_size)
    if key in _NOTE_CACHE:
        return _NOTE_CACHE[key]
    blocks, cur, cur_at, first_user, last_user = [], [], 0, None, ""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if '"message"' not in line:
                    continue
                try:
                    msg = (json.loads(line).get("message") or {})
                except ValueError:
                    continue
                role = msg.get("role")
                content = msg.get("content")
                if isinstance(content, str):
                    text = content
                else:
                    text = "\n".join(c.get("text", "") for c in (content or [])
                                     if isinstance(c, dict) and c.get("type") == "text")
                if role == "user":
                    if first_user is None:
                        first_user = text
                    if cur:
                        blocks.append((cur_at, "\n\n".join(cur), last_user))
                        cur = []
                    last_user = text[:4000]
                elif role == "assistant" and len(text.split()) >= 60:
                    cur.append(text.strip())
                    cur_at = int((msg.get("timestamp") or 0) / 1000) or int(st.st_mtime)
        if cur:
            blocks.append((cur_at, "\n\n".join(cur), last_user))
    except OSError:
        return []
    # The Book app's own polishing chats are not notes.
    if first_user and first_user.startswith("The owner is editing their book in the Book app"):
        blocks = []
    blocks = [b for b in blocks if len(b[1].split()) >= 200]
    _NOTE_CACHE[key] = blocks
    return blocks


CHAPTER_REF = re.compile(r"\b(?:ch\.?|chapter|cap[ií]tulo|cap\.)\s*\d+|الفصل\s*\S+|第\s*\d+\s*章", re.I)


def _note_score(text: str, title: str, chapters: list, context: str = "") -> tuple:
    """(how clearly it is about this book, how much it reads like editing
    notes, how many chapters it points to by number, chapter titles named)."""
    low = text.lower()
    rel = 0
    if title and len(title) >= 4 and (title.lower() in low or title.lower() in context.lower()):
        rel += 4
    hits = sum(1 for c in chapters if len(c) >= 6 and c.lower() in low)
    rel += min(hits, 6) * 2
    return rel, min(len(NOTE_WORDS.findall(text)), 8), len(CHAPTER_REF.findall(text)), hits


def book_notes(title: str, chapters: list, book_words: int = 0) -> list:
    found = []
    # Files the agent saved (the book itself is too long to be notes about it).
    for root, depth in doc_dirs():
        base = root.rstrip("/").count("/")
        for dirpath, dirnames, filenames in os.walk(root):
            if dirpath.count("/") - base >= depth:
                dirnames[:] = []
            dirnames[:] = [d for d in dirnames if d not in DOC_SKIP_DIRS and not d.startswith(".")]
            for name in filenames:
                if not name.lower().endswith(DOC_EXTS):
                    continue
                if dirpath == WORKSPACE and name.endswith(".md") and name[:-3].isupper():
                    continue
                path = os.path.join(dirpath, name)
                try:
                    st = os.stat(path)
                except OSError:
                    continue
                if st.st_size > 5_000_000:
                    continue
                text = doc_text(path)
                n = len(text.split())
                if not 150 <= n <= 40_000:
                    continue
                rel, kw, refs, hits = _note_score(text, title, chapters)
                # The book itself (or another copy of it) is not notes about it.
                if (book_words and n >= 0.6 * book_words) or (chapters and hits >= max(3, len(chapters) // 2) and n >= 3000):
                    continue
                score = rel + kw
                if rel >= 2 and score >= 6:
                    found.append({"kind": "file", "name": re.sub(r"---[0-9a-f-]{8,}(?=\.[A-Za-z0-9]+$)", "", name),
                                  "when": int(st.st_mtime), "words": n, "text": text, "score": score,
                                  "key": path})
    # Long replies in the owner's chats, newest chats first.
    try:
        agents = os.listdir(SESSION_GLOB_DIR)
    except OSError:
        agents = []
    paths = []
    for a in agents:
        d = os.path.join(SESSION_GLOB_DIR, a, "sessions")
        try:
            paths += [os.path.join(d, f) for f in os.listdir(d) if f.endswith(".jsonl") and ".trajectory" not in f]
        except OSError:
            continue
    paths = sorted(paths, key=lambda p: -os.path.getmtime(p))[:80]
    for path in paths:
        for i, (when, text, asked) in enumerate(_chat_blocks(path)):
            rel, kw, refs, _ = _note_score(text, title, chapters, asked)
            score = rel + kw
            if (rel >= 2 and score >= 6) or (kw >= 6 and refs >= 2):
                found.append({"kind": "chat", "name": "", "when": when, "words": len(text.split()),
                              "text": text, "score": score, "key": f"{path}#{i}"})
    found.sort(key=lambda f: (-f["score"], -f["when"]))
    out = []
    for f in found[:5]:
        f["id"] = hashlib.sha256(f.pop("key").encode()).hexdigest()[:20]
        out.append(f)
    return out


NOTES_ASK = (
    "Earlier you wrote the notes below about the owner's book. The owner now wants to work through "
    "them in the Book app. Turn them into a list of the concrete points, each one thing to change. "
    "For each point give: \"chapter\": the chapter it is about, copied exactly from the list of "
    "chapter titles below, or \"\" if it is about the whole book; \"quote\": a short phrase from the "
    "book it refers to, copied exactly, or \"\"; \"point\": what to change, in one or two sentences, "
    "in the language of the notes; \"kind\": one of spelling, grammar, style, structure, facts, other. "
    "Leave out praise and general remarks that ask for no change. Do not use any tools.\n"
    "Reply with only a JSON array, between a line <<<BEGIN>>> and a line <<<END>>>.\n\n"
)


POLISH_ASK = {
    "light": "Correct only spelling, grammar and punctuation. Change nothing else.",
    "smooth": ("Polish it: correct mistakes, untangle awkward or repetitive sentences and tighten "
               "wordy ones, so it reads smoothly. Keep the author's own voice and style."),
}


def polish_prompt(text: str, how, note: str) -> str:
    if how == "notes":
        ask = ("Apply these points from the notes you wrote earlier, only where they concern this passage, "
               "and change nothing else:\n" + note)
    else:
        ask = POLISH_ASK.get(how) or f"The author asks: {note}"
    return (
        "The owner is editing their book in the Book app and asked for help with this passage.\n"
        f"{ask}\n"
        "Keep the meaning, the facts, the names and the order of events. Do not add anything new, "
        "no headings, notes or comments. Keep every paragraph break. Write in the passage's own "
        "language. It is plain text: add no Markdown, HTML or other formatting marks; where a point asks "
        "for italics or bold, only remove stray marks such as asterisks. Do not use any tools and do not "
        "save anything to memory: this is only an edit.\n"
        "Reply with the edited passage only, between a line <<<BEGIN>>> and a line <<<END>>>.\n\n"
        f"<<<PASSAGE>>>\n{text}\n<<<END PASSAGE>>>"
    )


def polished_text(reply: str, original: str):
    m = re.search(r"<<<BEGIN>>>\s*\n?(.*?)\n?\s*<<<END>>>", reply or "", re.S)
    if not m:
        return None
    got = m.group(1).strip("\n")
    before, after = len(original.split()), len(got.split())
    if before and not (0.5 <= after / before <= 1.8):
        return None
    return got


def owner_app(slug):
    return next((a for a in owner_apps() if a["slug"] == slug), None)


# Long documents the owner already sent their agent (a book over WhatsApp or
# Telegram lands in OpenClaw's media folder, which apps cannot read). The Book
# app lists them so the owner does not have to find the file again (Dec 2026:
# a beta tester's 97,000-word book was on his Sudo and nobody knew where).
DOC_MEDIA = "/opt/sudo/openclaw/media"


def doc_dirs() -> list:
    """Where an owner's book may be: what they sent the agent, the agent's
    workspace, and the Pi's own Documents and Desktop folders (where agents
    save finished files for the owner)."""
    dirs = [(DOC_MEDIA, 4), (WORKSPACE, 3)]
    for home in sorted(glob.glob("/home/*/")):
        for sub in ("Documents", "Desktop"):
            d = os.path.join(home, sub)
            if os.path.isdir(d):
                dirs.append((d, 3))
    return dirs


DOC_EXTS = (".docx", ".txt", ".md", ".pdf")
DOC_SKIP_DIRS = {"memory", "knowledge", "sessions", "node_modules", ".git", "skills", "people"}
DOC_MIN_WORDS = 3000


def doc_text(path: str) -> str:
    low = path.lower()
    if low.endswith(".docx"):
        try:
            with zipfile.ZipFile(path) as z:
                xml = z.read("word/document.xml").decode("utf-8", "replace")
        except (OSError, KeyError, zipfile.BadZipFile):
            return ""
        xml = re.sub(r"</w:p>", "\n", xml)
        return html.unescape(re.sub(r"<[^>]+>", "", xml))
    if low.endswith(".pdf"):
        if not shutil.which("pdftotext"):
            return ""
        try:
            out = subprocess.run(["pdftotext", "-q", "-enc", "UTF-8", path, "-"],
                                 capture_output=True, timeout=60).stdout.decode("utf-8", "replace")
        except (OSError, subprocess.TimeoutExpired):
            return ""
        # One paragraph per blank-line block, not one per printed line.
        paras = [" ".join(b.split()) for b in re.split(r"\n\s*\n", out)]
        return "\n".join(p for p in paras if p)
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read(6_000_000)
    except OSError:
        return ""


_DOC_CACHE: dict = {}


def found_documents() -> list:
    out = []
    for root, depth in doc_dirs():
        base = root.rstrip("/").count("/")
        for dirpath, dirnames, filenames in os.walk(root):
            if dirpath.count("/") - base >= depth:
                dirnames[:] = []
            dirnames[:] = [d for d in dirnames if d not in DOC_SKIP_DIRS and not d.startswith(".")]
            for name in filenames:
                if not name.lower().endswith(DOC_EXTS):
                    continue
                path = os.path.join(dirpath, name)
                if dirpath == WORKSPACE and name.endswith(".md") and name[:-3].isupper():
                    continue        # Sudo's own AGENTS.md, TOOLS.md ...
                try:
                    st = os.stat(path)
                except OSError:
                    continue
                if st.st_size < 4_000 or st.st_size > 40_000_000:
                    continue
                key = (path, st.st_mtime, st.st_size)
                if key not in _DOC_CACHE:
                    _DOC_CACHE[key] = len(re.findall(r"\S+", doc_text(path)))
                n = _DOC_CACHE[key]
                if n < DOC_MIN_WORDS:
                    continue
                # OpenClaw names saved media <original>---<uuid>.<ext>.
                shown = re.sub(r"---[0-9a-f-]{8,}(?=\.[A-Za-z0-9]+$)", "", name)
                out.append({"id": hashlib.sha256(path.encode()).hexdigest()[:20], "name": shown,
                            "words": n, "modified": int(st.st_mtime), "path": path,
                            "sent": root == DOC_MEDIA,
                            "where": os.path.basename(root) if root not in (DOC_MEDIA, WORKSPACE) else ""})
    return sorted(out, key=lambda d: -d["modified"])[:12]


def remote_password_required() -> bool:
    """Whether the public link asks for a password. On unless switched off.

    Also off when no password has been set at all, since demanding one nobody
    knows would lock the owner out of their own device.
    """
    cfg = read_json_file(CONFIG)
    if not cfg.get("remote_password_enabled", True):
        return False
    return bool(read_text(PASS_HASH_FILE) or read_text(PASS_FILE))


def verify_password(password: str) -> bool:
    raw = read_text(PASS_HASH_FILE)
    if not raw:
        # Fallback: compare plaintext file (first boot edge case)
        stored = read_text(PASS_FILE)
        if not stored:
            return False
        return hmac.compare_digest(stored, password)

    try:
        algo, iters_s, salt_hex, hash_hex = raw.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iters = int(iters_s)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters)
        return hmac.compare_digest(dk, expected)
    except (ValueError, TypeError):
        return False


def set_password(password: str):
    if len(password) < 10 or len(password) > 128:
        raise ValueError("Password must be 10–128 characters")
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    line = f"pbkdf2_sha256$200000${salt.hex()}${dk.hex()}\n"
    os.makedirs("/etc/sudo", exist_ok=True)
    tmp = PASS_HASH_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(line)
    os.chmod(tmp, 0o600)
    os.replace(tmp, PASS_HASH_FILE)
    # Remove plaintext password after change
    try:
        if os.path.isfile(PASS_FILE):
            os.remove(PASS_FILE)
    except OSError:
        pass


def session_secret_key() -> bytes:
    sec = device_secret()
    if not sec:
        # Should not happen after factory install; fail closed for signing
        sec = "missing-device-secret"
    return sec.encode("utf-8")


# Sign-ins on the public link (and Tailscale), so Settings > Passwords &
# devices can list them and sign any of them out. A token stays signed and
# self-checking as before; this file adds who it was and when, and the ones
# signed out, which are refused until they would have expired anyway.
# Tokens made before this existed are recorded the first time they are seen,
# so nobody is signed out by the update.
SESSIONS_FILE = "/etc/sudo/sessions.json"
SESSIONS_LOCK = threading.Lock()
SESSION_SEEN_EVERY = 120   # seconds between "last active" writes per device


def _sessions_read():
    try:
        data = read_json_file(SESSIONS_FILE) if os.path.isfile(SESSIONS_FILE) else {}
    except Exception:
        data = {}
    if not isinstance(data, dict):
        data = {}
    data.setdefault("active", {})
    data.setdefault("revoked", {})
    now = int(time.time())
    for bucket in ("active", "revoked"):
        for k in [k for k, v in data[bucket].items()
                  if int((v.get("exp") if isinstance(v, dict) else v) or 0) < now]:
            data[bucket].pop(k, None)
    return data


def _sessions_write(data):
    """Best effort: a device that cannot write here must still let people
    sign in. Only signing a device out needs the write, and that reports it."""
    try:
        os.makedirs("/etc/sudo", exist_ok=True)
        tmp = SESSIONS_FILE + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, SESSIONS_FILE)
        return True
    except OSError:
        return False


def session_id(nonce):
    """What the page sees: never the nonce itself, which is half a token."""
    return hashlib.sha256(nonce.encode("utf-8")).hexdigest()[:16]


def device_label(ua):
    ua = ua or ""
    if "iPhone" in ua:
        dev = "iPhone"
    elif "iPad" in ua:
        dev = "iPad"
    elif "Android" in ua:
        dev = "Android"
    elif "Macintosh" in ua or "Mac OS X" in ua:
        dev = "Mac"
    elif "Windows" in ua:
        dev = "Windows"
    elif "CrOS" in ua:
        dev = "Chromebook"
    elif "Linux" in ua:
        dev = "Linux"
    else:
        dev = ""
    if "Edg/" in ua:
        app = "Edge"
    elif "SamsungBrowser" in ua:
        app = "Samsung Internet"
    elif "Firefox/" in ua or "FxiOS" in ua:
        app = "Firefox"
    elif "CriOS" in ua or ("Chrome/" in ua and "Chromium" not in ua):
        app = "Chrome"
    elif "Safari/" in ua:
        app = "Safari"
    elif ua:
        app = ua.split("/")[0][:24]
    else:
        app = ""
    return " · ".join(x for x in (dev, app) if x) or "Unknown device"


def session_note(nonce, exp, meta=None):
    """Record a sign-in, or refresh when it was last used. False if signed out."""
    with SESSIONS_LOCK:
        data = _sessions_read()
        if nonce in data["revoked"]:
            return False
        now = int(time.time())
        cur = data["active"].get(nonce)
        if cur is None:
            cur = {"exp": exp, "created": now, "seen": now, **(meta or {})}
            data["active"][nonce] = cur
            _sessions_write(data)
        elif now - int(cur.get("seen") or 0) > SESSION_SEEN_EVERY:
            cur["seen"] = now
            if meta:
                cur.update({k: v for k, v in meta.items() if v})
            _sessions_write(data)
        return True


def sessions_list(current_nonce=""):
    with SESSIONS_LOCK:
        data = _sessions_read()
    out = []
    for nonce, v in data["active"].items():
        out.append({
            "id": session_id(nonce),
            "device": device_label(v.get("ua")),
            "via": v.get("via") or "link",
            "country": v.get("country") or "",
            "created": v.get("created"),
            "seen": v.get("seen"),
            "current": nonce == current_nonce,
        })
    out.sort(key=lambda x: (not x["current"], -(x["seen"] or 0)))
    return out


def sessions_revoke(ids=None, keep_nonce=None):
    """Sign out the sessions with these ids, or every one but keep_nonce."""
    with SESSIONS_LOCK:
        data = _sessions_read()
        gone = 0
        for nonce, v in list(data["active"].items()):
            if nonce == keep_nonce:
                continue
            if ids is not None and session_id(nonce) not in ids:
                continue
            data["revoked"][nonce] = int(v.get("exp") or (time.time() + SESSION_TTL))
            data["active"].pop(nonce, None)
            gone += 1
        if gone and not _sessions_write(data):
            raise RuntimeError("Could not save that on this device.")
    return gone


def token_nonce(token):
    if not token or token.count(".") != 2:
        return ""
    return token.split(".", 2)[1]


def make_session_token() -> str:
    exp = int(time.time()) + SESSION_TTL
    nonce = secrets.token_hex(16)
    payload = f"{exp}.{nonce}"
    sig = hmac.new(session_secret_key(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def verify_session_token(token: str, meta=None) -> bool:
    if not token or token.count(".") != 2:
        return False
    exp_s, nonce, sig = token.split(".", 2)
    try:
        exp = int(exp_s)
    except ValueError:
        return False
    if exp < int(time.time()):
        return False
    if len(nonce) < 16 or len(sig) != 64:
        return False
    payload = f"{exp_s}.{nonce}"
    expected = hmac.new(session_secret_key(), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig):
        return False
    return session_note(nonce, exp, meta)


def rate_allow(key: str, limit: int, window: float) -> bool:
    now = time.time()
    with _lock:
        bucket = _buckets.setdefault(key, [])
        cutoff = now - window
        bucket[:] = [t for t in bucket if t >= cutoff]
        if len(bucket) >= limit:
            return False
        bucket.append(now)
        return True


def is_safe_relpath(rel: str) -> bool:
    if not rel or rel.startswith("/") or "\\" in rel:
        return False
    parts = rel.split("/")
    return ".." not in parts and all(p for p in parts)


def cloud_headers():
    did = read_device_id()
    sec = device_secret()
    headers = {"Content-Type": "application/json", "User-Agent": "sudo-dashboard/1.0"}
    if did:
        headers["X-Device-Id"] = did
    if sec:
        headers["X-Device-Secret"] = sec
    return headers


def cloud_request(method: str, path: str, body: dict | None = None, timeout: int = 30):
    url = read_api_base() + path
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=cloud_headers(), method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            payload = json.loads(raw) if raw else {"error": str(exc)}
        except json.JSONDecodeError:
            payload = {"error": raw[:300] or str(exc)}
        return exc.code, payload
    except Exception as exc:
        return 502, {"error": str(exc)}


def _logo_is_miss(path: str) -> bool:
    """A zero-byte cache file is a remembered 404, not a logo."""
    try:
        return os.path.getsize(path) == 0
    except OSError:
        return True


def _fetch_logo(slug: str) -> tuple[int, bytes | dict, str]:
    """Fetch one logo from Composio's public logo CDN.

    Returns (status, body, content_type). Composio serves SVGs; if they ever
    serve a raster instead, the content-type comes back with it so the
    browser still renders it.
    """
    req = urllib.request.Request(
        COMPOSIO_LOGO + "/" + slug,
        headers={"Accept": "image/svg+xml,image/*", "User-Agent": "sudo-dashboard/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, resp.read(), (resp.headers.get("Content-Type") or "image/svg+xml").split(";")[0]
    except urllib.error.HTTPError as exc:
        return exc.code, b"", "image/svg+xml"
    except Exception:
        return 502, b"", "image/svg+xml"


class DashboardHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "SudoDashboard/2"

    def log_message(self, format, *args):
        # Keep minimal access log without leaking secrets
        sys_stderr = getattr(self, "_stderr_log", None)
        msg = "%s - %s" % (self.client_address[0], format % args)
        try:
            with open("/var/log/sudo-dashboard.log", "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
        except OSError:
            pass
        if sys_stderr:
            pass

    def via_tunnel(self) -> bool:
        """True when this request arrived over the public Cloudflare link.

        Local requests hit the Pi directly and carry no forwarding headers;
        cloudflared adds them and the Host becomes *.trycloudflare.com.
        """
        host = (self.headers.get("Host") or "").split(":")[0].lower()
        if host.endswith(".trycloudflare.com"):
            return True
        pub = (public_url() or "").lower()
        if pub and host and host in pub:
            return True
        return bool(self.headers.get("X-Forwarded-For") or self.headers.get("Cf-Connecting-Ip"))

    def own_origin(self):
        """scheme://host this page was opened on, for OpenRouter to send the
        owner back to. None when the Host header is not a plain host name."""
        host = (self.headers.get("Host") or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9.-]{1,253}(:[0-9]{1,5})?|\[[0-9A-Fa-f:]{2,45}\](:[0-9]{1,5})?", host):
            return None
        name = host.rsplit(":", 1)[0].lower() if not host.startswith("[") else host
        https = ((self.headers.get("X-Forwarded-Proto") or "").lower() == "https"
                 or name.endswith((".trycloudflare.com", ".ts.net")))
        return f"{'https' if https else 'http'}://{host}"

    def client_ip(self) -> str:
        # Prefer proxy header only when behind local Caddy
        xff = self.headers.get("X-Forwarded-For", "")
        if remote_enabled() and xff:
            return xff.split(",")[0].strip()[:64]
        return self.client_address[0]

    def security_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Cache-Control", "no-store")
        # Strict CORS: same-origin only (browser same-origin requests omit CORS)
        origin = self.headers.get("Origin")
        if origin:
            # Only allow our own public domain or local hostnames
            allowed = False
            host = (self.headers.get("Host") or "").split(":")[0].lower()
            pub = (public_url() or "").lower()
            try:
                o = urllib.parse.urlparse(origin)
                ohost = (o.hostname or "").lower()
                if ohost in ("localhost", "127.0.0.1", host) or ohost.endswith(".local"):
                    allowed = True
                if pub and ohost in pub:
                    allowed = True
                if ohost.endswith(".trycloudflare.com"):
                    allowed = True
            except Exception:
                allowed = False
            if allowed:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
                self.send_header("Access-Control-Allow-Credentials", "true")
                self.send_header("Access-Control-Allow-Methods", "GET,POST,PATCH,DELETE,OPTIONS")
                self.send_header(
                    "Access-Control-Allow-Headers",
                    "Content-Type, Authorization",
                )

    def send_bytes(self, data, code=200, content_type="text/html; charset=utf-8", extra_headers=None):
        if isinstance(data, str):
            data = data.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.security_headers()
        if extra_headers:
            for k, v in extra_headers:
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, data, code=200, extra_headers=None):
        # Never cache API replies. Device state is shared between every phone
        # and laptop pointed at this box, so a cached /api/setup/status leaves
        # one of them insisting setup has not happened while another has
        # already finished it.
        headers = [("Cache-Control", "no-store, must-revalidate"), ("Pragma", "no-cache")]
        if extra_headers:
            headers.extend(extra_headers)
        self.send_bytes(
            json.dumps(data).encode("utf-8"),
            code=code,
            content_type="application/json",
            extra_headers=headers,
        )

    def send_composio_logo(self, slug: str):
        """Fetch a toolkit logo (SVG) from Composio and cache it on disk.

        The device may be offline while its dashboard is up on the home
        network, so the browser must never fetch the logo itself. Cache files
        live under /var/lib so they survive an app update (which replaces
        /opt/sudo-dashboard wholesale) but not a factory reset (which is what
        we want).
        """
        cache_dir = "/var/lib/sudo-logos"
        cache_path = os.path.join(cache_dir, slug + ".svg")
        data = None
        ctype = "image/svg+xml"
        if os.path.isfile(cache_path) and not _logo_is_miss(cache_path):
            try:
                with open(cache_path, "rb") as f:
                    data = f.read()
            except OSError:
                data = None
        if data is None:
            status, payload, ctype = _fetch_logo(slug)
            if status == 200 and isinstance(payload, bytes) and payload:
                data = payload
                try:
                    os.makedirs(cache_dir, exist_ok=True)
                    with open(cache_path, "wb") as f:
                        f.write(data)
                except OSError:
                    pass
            else:
                # Remember a miss so a grid full of unknown slugs does not
                # re-fetch every logo on every open. 404 is the right answer
                # and the UI falls back to a monogram.
                try:
                    os.makedirs(cache_dir, exist_ok=True)
                    with open(cache_path, "wb") as f:
                        f.write(b"")
                except OSError:
                    pass
                self.send_error(404)
                return
        self.send_bytes(
            data,
            content_type=ctype,
            extra_headers=[("Cache-Control", "public, max-age=86400")],
        )

    def read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", 0) or 0)
        if length < 0 or length > MAX_BODY:
            raise ValueError("Body too large")
        if length == 0:
            return b""
        return self.rfile.read(length)

    def read_body_json(self):
        raw = self.read_body().decode("utf-8")
        return json.loads(raw) if raw else {}

    def redirect(self, url, code=302):
        self.send_response(code)
        self.send_header("Location", url)
        self.send_header("Content-Length", "0")
        self.security_headers()
        self.end_headers()

    def get_cookie(self, name: str) -> str | None:
        raw = self.headers.get("Cookie")
        if not raw:
            return None
        c = SimpleCookie()
        try:
            c.load(raw)
        except Exception:
            return None
        if name in c:
            return c[name].value
        return None

    def session_ok(self) -> bool:
        # Bearer token (for API clients) or cookie
        auth = self.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            token = auth[7:].strip()
            return verify_session_token(token, self.session_meta())
        token = self.get_cookie(COOKIE_NAME)
        return verify_session_token(token or "", self.session_meta())

    def session_meta(self):
        host = (self.headers.get("Host") or "").split(":")[0].lower()
        via = "tailscale" if host.endswith(".ts.net") else ("link" if self.via_tunnel() else "home")
        return {
            "ua": (self.headers.get("User-Agent") or "")[:300],
            "via": via,
            "country": (self.headers.get("Cf-Ipcountry") or "")[:2],
        }

    def current_nonce(self):
        auth = self.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            return token_nonce(auth[7:].strip())
        return token_nonce(self.get_cookie(COOKIE_NAME) or "")

    def require_auth(self) -> bool:
        """Passwordless at home; a password over the public link.

        On the home network the door is already the front door -- someone has
        to be on the Wi-Fi. The Cloudflare link has no such door: it is a URL
        that works from anywhere, so it is the one place a password earns its
        keep. The owner can switch it off, and is told plainly what that means.
        """
        if not self.via_tunnel():
            return True
        if not remote_password_required():
            return True
        if self.session_ok():
            return True
        self.send_json({"error": "Password required", "auth_required": True}, code=401)
        return False

    def session_cookie_header(self, token: str) -> str:
        secure = remote_enabled() or (self.headers.get("X-Forwarded-Proto") == "https")
        parts = [
            f"{COOKIE_NAME}={token}",
            "Path=/",
            "HttpOnly",
            "SameSite=Strict",
            f"Max-Age={SESSION_TTL}",
        ]
        if secure:
            parts.append("Secure")
        return "; ".join(parts)

    def clear_cookie_header(self) -> str:
        return f"{COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"

    def handle_api(self, path: str) -> bool:
        # Public health (no secrets)
        if path == "/api/health":
            self.send_json({"ok": True, "remote": remote_enabled()})
            return True

        # Login / logout — rate limited
        if path == "/api/auth/login" and self.command == "POST":
            ip = self.client_ip()
            if not rate_allow(f"login:{ip}", LOGIN_MAX, LOGIN_WINDOW):
                self.send_json({"error": "Too many login attempts"}, code=429)
                return True
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            password = str(body.get("password") or "")
            # Constant-time-ish: always verify
            ok = verify_password(password)
            if not ok:
                time.sleep(0.4)
                self.send_json({"error": "Invalid password"}, code=401)
                return True
            token = make_session_token()
            self.send_json(
                {"ok": True},
                extra_headers=[("Set-Cookie", self.session_cookie_header(token))],
            )
            return True

        if path == "/api/auth/logout" and self.command == "POST":
            mine = self.current_nonce()
            if mine:
                with SESSIONS_LOCK:
                    data = _sessions_read()
                    v = data["active"].pop(mine, None)
                    data["revoked"][mine] = int((v or {}).get("exp") or (time.time() + SESSION_TTL))
                    _sessions_write(data)
            self.send_json(
                {"ok": True},
                extra_headers=[("Set-Cookie", self.clear_cookie_header())],
            )
            return True

        if path == "/api/auth/status":
            needed = self.via_tunnel() and remote_password_required()
            self.send_json({
                "authenticated": (not needed) or self.session_ok(),
                "auth_required": needed,
                "via_tunnel": self.via_tunnel(),
            })
            return True

        # OpenRouter sends the owner back here after they allow sudo. It sits
        # before the password check on purpose: the session cookie is
        # SameSite=Strict, so a browser arriving from openrouter.ai does not
        # carry it. What guards it instead is the state, which only a signed-in
        # /api/openrouter/start can have issued, and the verifier, which never
        # leaves this process.
        if path == OR_CALLBACK_PATH and self.command == "GET":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            code = (q.get("code") or [""])[0]
            state = (q.get("state") or [""])[0]
            if not code:
                result = "denied"      # they said no; OpenRouter sends no state then
            elif not state:
                result = "expired"
            else:
                out = openrouter_finish(code, state)
                result = "ok" if out["ok"] else out["reason"]
            self.redirect(f"/?openrouter={result}")
            return True

        # The other half of "Next" on the home link: the one-time code becomes
        # a session on this (public) address. Before the password check, like
        # the OpenRouter callback, because the owner is not signed in here
        # yet. The page then moves itself to /, so the SameSite=Strict cookie
        # goes along -- a redirect from a cross-site arrival would drop it.
        if path == HANDOFF_PATH and self.command == "GET":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if not handoff_take((q.get("t") or [""])[0]):
                self.redirect("/")
                return True
            page = (b'<!doctype html><meta charset="utf-8"><meta name="viewport" '
                    b'content="width=device-width,initial-scale=1"><title>sudo</title>'
                    b'<script>location.replace("/")</script>')
            self.send_bytes(page, extra_headers=[
                ("Set-Cookie", self.session_cookie_header(make_session_token())),
                ("Cache-Control", "no-store"),
            ])
            return True

        # Everything below requires session
        if not self.require_auth():
            return True

        if path == "/api/setup/handoff" and self.command == "POST":
            # Only from home: on the public link it would hand out sessions.
            if self.via_tunnel():
                self.send_json({"error": "Only on your home Wi-Fi"}, code=403)
                return True
            # And only during setup. Being on the Wi-Fi already opens the home
            # page with no password, but a session on the public link outlives
            # the visit: a guest could take one home. After setup, the link
            # asks for the password like everywhere else.
            if read_json_file(CONFIG).get("profile_done"):
                self.send_json({"error": "Setup is already done"}, code=403)
                return True
            if not remote_enabled():
                cfg = read_json_file(CONFIG)
                cfg["remote_access"] = True
                write_json_file(CONFIG, cfg)
                run_remote_access(True)
                self.send_json({"starting": True})
                return True
            url = public_url()
            if not url:
                self.send_json({"starting": True})
                return True
            self.send_json({"url": url.rstrip("/") + HANDOFF_PATH + "?t=" + handoff_issue()})
            return True

        if path == "/api/openrouter/start" and self.command == "GET":
            # Opened in a new tab, so this answers with a redirect, not JSON.
            # mode=code asks OpenRouter to show a code to paste instead of
            # sending the owner back, for when the way back does not work.
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            want_code = (q.get("mode") or [""])[0] == "code"
            self.redirect(openrouter_begin(None if want_code else self.own_origin()))
            return True

        if path == "/api/openrouter/code" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            out = openrouter_finish(str(body.get("code") or ""), None)
            if out["ok"]:
                self.send_json({"ok": True, **setup_status(include_sensitive=False)})
            else:
                self.send_json({"ok": False, "reason": out["reason"]})
            return True

        if path == "/api/openrouter/state" and self.command == "GET":
            self.send_json({"result": _or_last.get("result"), "at": _or_last.get("at", 0)})
            return True

        if path == "/api/openrouter/account" and self.command == "GET":
            self.send_json(openrouter_account(read_json_file(CONFIG)))
            return True

        if path == "/api/setup/status":
            self.send_json(setup_status(include_sensitive=False))
            return True

        if path == "/api/device-id":
            # Authenticated only — never public
            self.send_json({"device_id": read_device_id()})
            return True

        if path == "/api/config":
            self.send_json(setup_status(include_sensitive=True))
            return True

        if path == "/api/connectors/logo":
            # Proxied rather than hot-linked: the dashboard runs on the home
            # network and may have no route to the internet, and this keeps
            # the whole grid inside one origin (no third-party requests from
            # the owner's device). Cached on disk so a household of phones
            # fetches each logo once.
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            slug = (qs.get("slug", [""])[0] or "").strip().lower()
            if not slug or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,63}", slug):
                self.send_error(400)
                return True
            self.send_composio_logo(slug)
            return True

        if path == "/api/access":
            ips = []
            try:
                out = subprocess.run(
                    ["hostname", "-I"],
                    capture_output=True,
                    text=True,
                    timeout=3,
                )
                ips = [x for x in out.stdout.split() if x]
            except Exception:
                pass
            url = public_url()
            self.send_json(
                {
                    "lan_urls": [f"http://{ip}/" for ip in ips[:4]],
                    "mdns": "http://raspberrypi.local/",
                    "remote_enabled": remote_enabled(),
                    "public_url": url,
                    "remote_starting": remote_enabled() and not url,
                }
            )
            return True

        if path == "/api/remote-access":
            if self.command == "GET":
                self.send_json(
                    {
                        "enabled": remote_enabled(),
                        "wanted": bool(read_json_file(CONFIG).get("remote_access", False)),
                        "public_url": public_url(),
                        "starting": remote_enabled() and not public_url(),
                    }
                )
                return True
            if self.command == "POST":
                try:
                    body = self.read_body_json()
                except (ValueError, json.JSONDecodeError):
                    self.send_json({"error": "Invalid JSON"}, code=400)
                    return True
                want = bool(body.get("enabled", True))
                cfg = read_json_file(CONFIG)
                cfg["remote_access"] = want
                # Turned off by the owner: stays off, through every update.
                cfg["remote_access_user_off"] = not want
                write_json_file(CONFIG, cfg)
                run_remote_access(want)
                self.send_json({"ok": True, "enabled": want})
                return True

        if path == "/api/auth/password" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            current = str(body.get("current_password") or "")
            new = str(body.get("new_password") or "")
            if not verify_password(current):
                self.send_json({"error": "Current password incorrect"}, code=401)
                return True
            try:
                set_password(new)
            except ValueError as exc:
                self.send_json({"error": str(exc)}, code=400)
                return True
            try:
                sessions_revoke(keep_nonce=self.current_nonce())
            except RuntimeError:
                pass
            token = make_session_token()
            self.send_json(
                {"ok": True},
                extra_headers=[("Set-Cookie", self.session_cookie_header(token))],
            )
            return True

        if path == "/api/agent/names" and self.command == "POST":
            # Just the two names, from Settings > Names. The profile route
            # rewrites personality and model too, so it is not used for this.
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            cfg = read_json_file(CONFIG)
            agent = str(body.get("agent_name") or "").strip()[:32]
            user = str(body.get("user_name") or "").strip()[:64]
            if agent:
                cfg["agent_name"] = agent
            if user:
                cfg["user_name"] = user
            write_json_file(CONFIG, cfg)
            apply_settings()
            self.send_json({"ok": True, **setup_status(include_sensitive=False)})
            return True

        if path == "/api/agent/profile":
            if self.command == "GET":
                cfg = read_json_file(CONFIG)
                self.send_json(
                    {
                        "user_name": cfg.get("user_name"),
                        "agent_name": cfg.get("agent_name", "sudo"),
                        "personality": cfg.get("personality", "friendly"),
                        "model": resolve_model(cfg.get("model")),
                        "profile_done": bool(cfg.get("profile_done")),
                        "remote_access": cfg.get("remote_access", False),
                        "country": read_wifi_country(),
                    }
                )
                return True
            if self.command == "POST":
                try:
                    body = self.read_body_json()
                except (ValueError, json.JSONDecodeError):
                    self.send_json({"error": "Invalid JSON"}, code=400)
                    return True
                allowed_personality = {"friendly", "concise", "analytical", "creative", "professional"}
                personality = body.get("personality", "friendly")
                model = body.get("model", DEFAULT_MODEL)
                if personality not in allowed_personality:
                    personality = "friendly"
                model = resolve_model(model)
                cfg = read_json_file(CONFIG)
                cfg["user_name"] = (body.get("user_name") or "friend").strip()[:64]
                cfg["agent_name"] = (body.get("agent_name") or "sudo").strip()[:32]
                cfg["personality"] = personality
                cfg["model"] = model
                # First run from the welcome: the personality step still
                # follows, and a reload should land back on it.
                if body.get("welcome") and not cfg.get("profile_done"):
                    cfg["welcome_pending"] = "personality"
                cfg["profile_done"] = True
                theme = body.get("theme")
                if theme in ALLOWED_THEMES:
                    cfg["theme"] = theme

                routing = body.get("routing_mode")
                if routing in ROUTING_MODES:
                    cfg["routing_mode"] = routing

                if "prefer_local" in body:
                    cfg["prefer_local"] = bool(body.get("prefer_local"))
                if "remote_access" in body:
                    cfg["remote_access"] = bool(body.get("remote_access"))
                elif "remote_access" not in cfg:
                    cfg["remote_access"] = False
                write_json_file(CONFIG, cfg)

                country = str(body.get("country") or "").strip().upper()
                if re.fullmatch(r"[A-Z]{2}", country) and country != read_wifi_country():
                    try:
                        os.makedirs(os.path.dirname(WIFI_COUNTRY_FILE), exist_ok=True)
                        tmp = WIFI_COUNTRY_FILE + ".tmp"
                        with open(tmp, "w", encoding="utf-8") as f:
                            f.write(country + "\n")
                        os.replace(tmp, WIFI_COUNTRY_FILE)
                        apply_wifi_country(country)
                    except OSError:
                        pass

                apply_settings()
                # Only when it actually changes: starting the tunnel again
                # gives it a new address, which signed out whoever was on the
                # old one -- including an owner mid-setup on that link.
                if bool(cfg.get("remote_access")) != remote_enabled():
                    run_remote_access(bool(cfg.get("remote_access")))
                self.send_json({"ok": True, **setup_status(include_sensitive=False)})
                return True

        if path == "/api/device/login-password":
            user, _ = login_user()
            if self.command == "GET":
                # Shown on the home network only, like the SSH password.
                self.send_json({
                    "user": user,
                    "password": None if self.via_tunnel() else read_text(SSH_PASSWORD_FILE),
                    "known": bool(read_text(SSH_PASSWORD_FILE)),
                    "hidden_remotely": bool(self.via_tunnel()),
                })
                return True
            if self.command == "POST":
                if self.via_tunnel():
                    self.send_json({"error": "Change the Pi password from your home Wi-Fi."}, code=403)
                    return True
                try:
                    body = self.read_body_json()
                except (ValueError, json.JSONDecodeError):
                    self.send_json({"error": "Invalid JSON"}, code=400)
                    return True
                if body.get("generate"):
                    password = "".join(secrets.choice(PW_ALPHABET) for _ in range(16))
                else:
                    password = str(body.get("password") or "")
                    if len(password) < 8 or len(password) > 64:
                        self.send_json({"error": "Use 8 to 64 characters."}, code=400)
                        return True
                    if any(ord(c) < 32 or ord(c) == 127 for c in password):
                        self.send_json({"error": "Use letters, numbers and symbols only."}, code=400)
                        return True
                try:
                    user = set_login_password(password)
                except Exception as exc:  # noqa: BLE001
                    self.send_json({"error": str(exc)}, code=500)
                    return True
                self.send_json({"ok": True, "user": user, "password": password, "known": True})
                return True

        if path == "/api/agent/ssh":
            cfg = read_json_file(CONFIG)
            user, _ = login_user()

            if self.command == "GET":
                # The password is deliberately withheld over the public tunnel:
                # the dashboard has no login, so anyone holding that URL would
                # otherwise be handed shell access.
                pw = None
                if not self.via_tunnel():
                    pw = read_text(SSH_PASSWORD_FILE)
                self.send_json(
                    {
                        "enabled": ssh_enabled(),
                        "auth": cfg.get("ssh_auth", "password"),
                        "user": user,
                        "host": (self.headers.get("Host") or "raspberrypi.local").split(":")[0],
                        "password": pw,
                        "password_hidden_remotely": bool(self.via_tunnel()),
                    }
                )
                return True

            if self.command == "POST":
                try:
                    body = self.read_body_json()
                except (ValueError, json.JSONDecodeError):
                    self.send_json({"error": "Invalid JSON"}, code=400)
                    return True

                want = bool(body.get("enabled"))
                if not want:
                    disable_ssh()
                    cfg["ssh_enabled"] = False
                    write_json_file(CONFIG, cfg)
                    # The password itself stays: it is the Pi's own password,
                    # which sudo still asks for (Home > On-device models).
                    self.send_json({"ok": True, "enabled": False})
                    return True

                key = str(body.get("public_key") or "").strip()
                try:
                    if key:
                        if not key.startswith(SSH_KEY_PREFIXES) or len(key) > 2048:
                            self.send_json(
                                {"error": "That doesn't look like a public key — it should "
                                          "start with ssh-ed25519 or ssh-rsa"},
                                code=400,
                            )
                            return True
                        user = install_ssh_key(key)
                        cfg["ssh_auth"] = "key"
                        password = None
                    else:
                        user, password = set_ssh_password()
                        cfg["ssh_auth"] = "password"

                except Exception as exc:
                    self.send_json({"error": str(exc)}, code=500)
                    return True

                cfg["ssh_enabled"] = True
                write_json_file(CONFIG, cfg)
                self.send_json(
                    {
                        "ok": True,
                        "enabled": True,
                        "auth": cfg["ssh_auth"],
                        "user": user,
                        "host": (self.headers.get("Host") or "raspberrypi.local").split(":")[0],
                        "password": password,
                    }
                )
                return True

        if path == "/api/agent/devtools":
            user, _ = login_user()
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            tool = (qs.get("tool", ["claude"])[0] or "claude").lower()
            if tool not in DEVTOOLS:
                self.send_json({"error": "Unknown tool"}, code=400)
                return True
            if self.command == "GET":
                self.send_json({**devtools_state(tool), "user": user})
                return True

            if self.command == "POST":
                if not os.path.isfile(DEVTOOLS_SCRIPT):
                    self.send_json(
                        {"error": "Installer missing — re-flash this device to get it"},
                        code=500,
                    )
                    return True
                current = devtools_state(tool)
                if current["state"] == "installing":
                    self.send_json({"ok": True, **current, "user": user})
                    return True
                # Detached: this outlives the request by several minutes.
                try:
                    status_file = f"{DEVTOOLS_STATUS}-{tool}"
                    write_json_file(
                        status_file,
                        {"state": "installing", "message": "Starting…", "updated": int(time.time())},
                    )
                    os.chmod(status_file, 0o644)
                    # apt-get writes /usr, which ProtectSystem=full blocks,
                    # so this runs as a transient unit outside our sandbox.
                    run_privileged(
                        f"sudo-devtools-{tool}", DEVTOOLS_SCRIPT, tool, wait=False, timeout=20
                    )
                except Exception as exc:
                    self.send_json({"error": str(exc)}, code=500)
                    return True
                self.send_json(
                    {"ok": True, "tool": tool, "label": DEVTOOLS[tool][0],
                     "state": "installing", "message": "Starting…",
                     "installed": False, "user": user}
                )
                return True

        # ── WhatsApp through OpenClaw (owner's account, agent's own number) ──
        if path == "/api/agent/whatsapp" and self.command == "GET":
            self.send_json({"backend": agent_backend(), **openclaw_whatsapp_state()})
            return True

        # Home app.
        if path.startswith("/api/home"):
            if home_scan is None:
                self.send_json({"error": "The Home app is not available on this device"}, code=503)
                return True
            # The address of whoever is looking, only when they are on the home
            # network: through the remote tunnel it is the tunnel's, not theirs.
            viewer = "" if self.via_tunnel() else self.client_address[0]
            if path == "/api/home" and self.command == "GET":
                self.send_json(home_scan.snapshot(viewer))
                return True
            try:
                body = self.read_body_json() if self.command == "POST" else {}
            except (ValueError, json.JSONDecodeError):
                body = {}
            if not isinstance(body, dict):
                body = {}
            if path == "/api/home/device" and self.command == "POST" and body.get("remove"):
                mac = str(body.get("mac") or "").lower()
                if not home_scan.remove_device(mac):
                    self.send_json({"error": "No such device"}, code=404)
                    return True
                # Its kids profile and its screen-time history go with it.
                if home_filter is not None:
                    try:
                        if mac in home_filter.profiles():
                            home_filter.set_profile(mac, {"profile": "none"}, home_scan.devices_raw())
                    except Exception as exc:      # noqa: BLE001
                        print(f"kids profile cleanup failed: {exc}")
                    try:
                        os.remove(os.path.join("/opt/sudo/home/screentime", re.sub(r"[^0-9a-f]", "", mac) + ".json"))
                    except OSError:
                        pass
                self.send_json(home_scan.snapshot(viewer))
                return True
            if path == "/api/home/device" and self.command == "POST":
                if not home_scan.update_device(str(body.get("mac") or "").lower(), body):
                    self.send_json({"error": "No such device"}, code=404)
                    return True
                self.send_json(home_scan.snapshot(viewer))
                return True
            if path == "/api/home/settings" and self.command == "POST":
                home_scan.save_settings(body)
                home_scan.scan_now()
                self.send_json(home_scan.snapshot(viewer))
                return True
            if path == "/api/home/scan" and self.command == "POST":
                home_scan.scan_now()
                self.send_json({"ok": True})
                return True
            # The Screen time app: trends for one watched device, or all of them.
            if path == "/api/home/trends" and self.command == "GET":
                if home_filter is None:
                    self.send_json({"error": "Screen time is not available on this device"}, code=503)
                    return True
                q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                want = (q.get("mac") or ["all"])[0].lower()
                days = 30 if (q.get("days") or ["7"])[0] == "30" else 7
                devices = home_scan.devices_raw()
                watched = list(home_filter.profiles())
                macs = watched if want == "all" else [m for m in watched if m == want]
                for m in macs:
                    try:
                        screen_time.refresh(m, (devices.get(m) or {}).get("ip"))
                    except Exception as exc:      # noqa: BLE001
                        print(f"screen time refresh failed: {exc}")
                out = screen_time.summary(macs, days) if macs else {"series": [], "top": [], "hours": [0] * 24,
                                                                       "today": 0, "period_total": 0, "days": days,
                                                                       "has_history": False}
                out["mac"] = want
                self.send_json(out)
                return True
            # Kids profiles and screen time.
            if path.startswith("/api/home/filter") or path == "/api/home/screentime":
                if home_filter is None:
                    self.send_json({"error": "Parental controls are not available on this device"}, code=503)
                    return True
                devices = home_scan.devices_raw()
                if path == "/api/home/filter" and self.command == "GET":
                    self.send_json(home_filter.snapshot(devices, home_scan.own_ip()))
                    return True
                if path == "/api/home/filter/setup" and self.command == "POST":
                    result = home_filter.install(run_privileged)
                    if result.returncode != 0:
                        self.send_json({"error": "Could not start the setup"}, code=500)
                        return True
                    self.send_json(home_filter.snapshot(devices, home_scan.own_ip()))
                    return True
                if path == "/api/home/filter/device" and self.command == "POST":
                    mac = str(body.get("mac") or "").lower()
                    if mac not in devices:
                        self.send_json({"error": "No such device"}, code=404)
                        return True
                    try:
                        home_filter.set_profile(mac, body, devices)
                    except Exception as exc:      # noqa: BLE001
                        self.send_json({"error": f"The filter did not accept that: {exc}"}, code=502)
                        return True
                    self.send_json(home_filter.snapshot(devices, home_scan.own_ip()))
                    return True
                if path == "/api/home/screentime" and self.command == "GET":
                    q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                    mac = (q.get("mac") or [""])[0].lower()
                    days = max(1, min(7, int((q.get("days") or ["7"])[0] or 7)))
                    self.send_json(home_filter.screen_time((devices.get(mac) or {}).get("ip", ""), days))
                    return True

        if path == "/api/agent/crm" and self.command == "GET":
            self.send_json(crm_people())
            return True

        if path == "/api/agent/whatsapp/setup" and self.command == "POST":
            if agent_backend() != "openclaw":
                self.send_json({"error": "This needs the OpenClaw agent"}, code=409)
                return True
            write_json_file(WA_OC_STATUS, {"state": "installing", "message": "Starting…",
                                           "updated": int(time.time() * 1000)})
            result = run_privileged("sudo-openclaw-whatsapp", WA_OC_INSTALL, wait=False, timeout=20)
            if result.returncode != 0:
                write_json_file(WA_OC_STATUS, {"state": "error",
                                               "message": "Could not start the installer.",
                                               "updated": int(time.time() * 1000)})
            self.send_json(openclaw_whatsapp_state())
            return True

        if path == "/api/agent/whatsapp/owner-number" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            number = re.sub(r"[\s()-]", "", str(body.get("owner_number") or ""))
            if number and not E164.match(number):
                self.send_json({"error": "Use your full number with country code, like +15551234567"},
                               code=400)
                return True
            cfg = read_json_file(CONFIG)
            if number:
                cfg["whatsapp_owner_number"] = number
            else:
                cfg.pop("whatsapp_owner_number", None)
            write_json_file(CONFIG, cfg)
            apply_settings()
            self.send_json(openclaw_whatsapp_state())
            return True

        if path == "/api/agent/whatsapp/contacts" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            if not isinstance(body, dict):
                body = {}
            action = body.get("action")
            # Deleting the agent's page on someone. Not the WhatsApp list, so
            # it returns before that file is rewritten (a write there reruns
            # configure-openclaw.sh).
            if action == "forget_page":
                file = os.path.basename(str(body.get("file") or ""))
                target = os.path.join(PEOPLE_DIR, file)
                if not file.endswith(".md") or not os.path.isfile(target):
                    self.send_json({"error": "That page isn't there any more"}, code=404)
                    return True
                os.remove(target)
                self.send_json({"ok": True})
                return True
            data = read_wa_contacts()
            number = re.sub(r"[\s()-]", "", str(body.get("number") or ""))
            if action == "add":
                name = str(body.get("name") or "").strip()[:80]
                if not E164.match(number):
                    self.send_json({"error": "Use the full number with country code, like +15551234567"}, code=400)
                    return True
                if not name:
                    self.send_json({"error": "Add a name so you and your agent know who this is"}, code=400)
                    return True
                existing = next((c for c in data["contacts"] if c.get("number") == number), None)
                if existing:
                    existing["name"] = name
                    if "can_reply" in body:
                        existing["allow_reply"] = bool(body.get("can_reply"))
                else:
                    entry = {"name": name, "number": number, "added_by": "owner",
                             "added_at": int(time.time() * 1000)}
                    if "can_reply" in body:
                        entry["allow_reply"] = bool(body.get("can_reply"))
                    data["contacts"].append(entry)
            elif action == "remove":
                data["contacts"] = [c for c in data["contacts"] if c.get("number") != number]
            elif action == "agent_can_add":
                data["agent_can_add"] = bool(body.get("value"))
            elif action == "can_reply":
                person = next((c for c in data["contacts"] if c.get("number") == number), None)
                if not person:
                    self.send_json({"error": "Nobody on the list matches that"}, code=404)
                    return True
                person["allow_reply"] = bool(body.get("value"))
            else:
                self.send_json({"error": "Unknown action"}, code=400)
                return True
            write_json_file(WA_CONTACTS, data)
            self.send_json(openclaw_whatsapp_state())
            return True

        if path == "/api/agent/whatsapp/preferences" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            if not isinstance(body, dict):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            cfg = read_json_file(CONFIG)
            # Partial updates: a toggle sends only its own field.
            if "read_others" in body:
                read_others = bool(body.get("read_others"))
                cfg["whatsapp_read_others"] = read_others
                # The observer plugin reads its own file live, so this takes
                # effect on the very next message -- no gateway restart.
                write_json_file(WA_OBSERVER, {**read_json_file(WA_OBSERVER, {}),
                                              "read_others": read_others})
            if "in_summary" in body:
                cfg["whatsapp_in_summary"] = bool(body.get("in_summary"))
            write_json_file(CONFIG, cfg)
            # configure-openclaw.sh re-derives the channel config (and, on a
            # fresh device, seeds the observer file).
            apply_settings()
            observer = read_wa_observer(cfg)
            self.send_json({"read_others": observer["read_others"],
                            "in_summary": bool(cfg.get("whatsapp_in_summary", False))})
            return True

        # Telegram: make a bot, paste its token, say hi to it, confirm it was
        # you. The bot then answers that one person (configure-openclaw.sh).
        if path == "/api/app-icon":
            try:
                if self.command == "POST":
                    length = int(self.headers.get("Content-Length", 0) or 0)
                    if length <= 0 or length > APP_ICON_MAX:
                        raise ValueError("That picture is too big. Try a smaller one.")
                    query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                    save_app_icon(self.rfile.read(length), (query.get("choice") or [""])[0])
                elif self.command == "DELETE":
                    for p in (APP_ICON, APP_ICON_META):
                        if os.path.isfile(p):
                            os.remove(p)
            except ValueError as exc:
                self.send_json({"error": str(exc)}, code=400)
                return True
            self.send_json(app_icon_state())
            return True

        if path == "/api/agent/install/retry" and self.command == "POST":
            if os.path.isfile(OPENCLAW_BIN):
                self.send_json({"ok": True, "agent_backend": "openclaw"})
                return True
            try:
                subprocess.run(["systemctl", "reset-failed", OPENCLAW_INSTALL_UNIT],
                               capture_output=True, timeout=10)
                subprocess.run(["systemctl", "start", "--no-block", OPENCLAW_INSTALL_UNIT],
                               capture_output=True, timeout=10)
            except (OSError, subprocess.SubprocessError) as exc:
                self.send_json({"error": f"Couldn't start the install ({exc})"}, code=500)
                return True
            _install_failed_cache["at"] = 0.0
            self.send_json({"ok": True, "agent_backend": "provisioning"})
            return True

        if path == "/api/agent/channels/telegram" and self.command == "GET":
            self.send_json(telegram_state())
            return True

        if path.startswith("/api/agent/channels/telegram/") and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            action = path.rsplit("/", 1)[-1]
            cfg = read_json_file(CONFIG)
            tg = dict(cfg.get("telegram") or {})
            try:
                if action == "token":
                    token = str(body.get("token") or "").strip()
                    if not TELEGRAM_TOKEN_RE.match(token):
                        raise ValueError("That doesn't look like a bot token. It looks like 123456789:ABC… "
                                         "and comes from @BotFather.")
                    me = telegram_call(token, "getMe")
                    changed = token != tg.get("token")
                    tg.update({"token": token, "bot_username": me.get("username"),
                               "bot_name": me.get("first_name")})
                    if changed:
                        for k in ("owner_id", "owner_name"):
                            tg.pop(k, None)
                    cfg["telegram"] = tg
                    write_json_file(CONFIG, cfg)
                    if changed:
                        apply_settings()
                    self.send_json(telegram_state(cfg))
                elif action == "find":
                    if not tg.get("token"):
                        raise ValueError("Paste your bot's token first.")
                    if str(tg.get("owner_id") or "").strip():
                        raise ValueError("Telegram is already connected.")
                    updates = telegram_call(tg["token"], "getUpdates",
                                            {"timeout": 0, "allowed_updates": json.dumps(["message"])})
                    person = None
                    for update in reversed(updates or []):
                        msg = update.get("message") or {}
                        if (msg.get("chat") or {}).get("type") == "private" and msg.get("from"):
                            person = msg["from"]
                            break
                    if not person or person.get("is_bot"):
                        self.send_json({"found": False})
                    else:
                        _telegram_candidate[tg["token"]] = person
                        name = " ".join(x for x in (person.get("first_name"), person.get("last_name")) if x)
                        self.send_json({"found": True, "name": name, "username": person.get("username")})
                elif action == "confirm":
                    person = _telegram_candidate.get(tg.get("token") or "")
                    if not person:
                        raise ValueError("Send your bot a message first, then try again.")
                    name = " ".join(x for x in (person.get("first_name"), person.get("last_name")) if x)
                    tg.update({"owner_id": str(person["id"]), "owner_name": name or person.get("username")})
                    cfg["telegram"] = tg
                    write_json_file(CONFIG, cfg)
                    _telegram_candidate.pop(tg["token"], None)
                    agent = cfg.get("agent_name") or "sudo"
                    try:
                        telegram_call(tg["token"], "sendMessage", {
                            "chat_id": person["id"],
                            "text": f"You're connected. This chat now goes to {agent}. "
                                    "Give it a minute to wake up, then say hi."})
                    except ValueError:
                        pass
                    apply_settings()
                    self.send_json(telegram_state(cfg))
                elif action == "remove":
                    cfg.pop("telegram", None)
                    write_json_file(CONFIG, cfg)
                    apply_settings()
                    self.send_json({"state": "none"})
                else:
                    self.send_json({"error": "Not found"}, code=404)
            except ValueError as error:
                self.send_json({"error": str(error)}, code=400)
            return True

        if path == "/api/agent/whatsapp/qr" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            account = body.get("account")
            if account not in ("owner", "agent"):
                self.send_json({"error": "Unknown account"}, code=400)
                return True
            # The agent only starts once it has a brain: before that the
            # config step skips and the gateway refuses the stub config the
            # plugin install leaves. Waiting would never produce a code.
            if not credit_auto_start():
                self.send_json({"error": NEEDS_BRAIN_ERROR}, code=409)
                return True
            try:
                payload = openclaw_rpc_patient("web.login.start", {"accountId": account}, timeout=45)
            except Exception as exc:
                print(f"whatsapp qr ({account}) failed: {exc}", flush=True)
                self.send_json({"error": "Your agent is still getting WhatsApp ready. Wait a minute, then press Show QR code again."}, code=502)
                return True
            self.send_json({"qr": payload.get("qrDataUrl"), "message": payload.get("message", "")})
            return True

        # The page holds this open while a code is on screen. The gateway only
        # starts the account's channel when a wait sees the login finish, so a
        # scan without it links the phone but leaves nobody listening.
        if path == "/api/agent/whatsapp/wait" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            account = body.get("account")
            if account not in ("owner", "agent"):
                self.send_json({"error": "Unknown account"}, code=400)
                return True
            params = {"accountId": account, "timeoutMs": 25000}
            if isinstance(body.get("qr"), str) and body["qr"].startswith("data:image"):
                params["currentQrDataUrl"] = body["qr"]
            try:
                payload = openclaw_rpc_patient("web.login.wait", params, timeout=40)
            except Exception as exc:
                self.send_json({"error": str(exc)}, code=502)
                return True
            message = str(payload.get("message") or "")
            # No login in flight (expired, failed or replaced): the page asks
            # for a fresh code rather than waiting on a dead one.
            restart = not payload.get("connected") and not payload.get("qrDataUrl") \
                and not message.startswith("Still waiting")
            self.send_json({
                "connected": bool(payload.get("connected")),
                "qr": payload.get("qrDataUrl"),
                "restart": restart,
                "message": message,
            })
            return True

        if path == "/api/agent/whatsapp/unlink" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            account = body.get("account")
            if account not in ("owner", "agent"):
                self.send_json({"error": "Unknown account"}, code=400)
                return True
            try:
                openclaw_rpc("channels.logout", {"channel": "whatsapp", "accountId": account})
            except Exception as exc:
                self.send_json({"error": str(exc)}, code=502)
                return True
            cfg = read_json_file(CONFIG)
            numbers = dict(cfg.get("whatsapp_numbers") or {})
            numbers.pop(account, None)
            cfg["whatsapp_numbers"] = numbers
            write_json_file(CONFIG, cfg)
            apply_settings()
            self.send_json(openclaw_whatsapp_state())
            return True

        if path == "/api/agent/channels/whatsapp":
            if self.command == "GET":
                info = whatsapp_state()
                # A stale "installing" would otherwise poll forever with no
                # way out. Report it as a stopped attempt so the panel stops
                # spinning and the owner can click Set up again (which now
                # re-launches).
                if whatsapp_install_stale():
                    info = dict(info)
                    info["state"] = "error"
                    info["message"] = (
                        "Setup stopped before it finished — no progress for a "
                        "while. Tap Set up to try again."
                    )
                self.send_json(info)
                return True

            if self.command == "POST":
                if not os.path.isfile(WHATSAPP_INSTALL_SCRIPT):
                    self.send_json(
                        {"error": "Installer missing — re-flash this device to get it"},
                        code=500,
                    )
                    return True
                current = whatsapp_state()
                if current["state"] in ("qr", "connected", "reconnecting"):
                    # Already linked or actively pairing -- nothing to kick off.
                    # A second click here most often means "show me the QR
                    # again", and the status the poll already reads covers
                    # that without running the installer again.
                    self.send_json({"ok": True, **current})
                    return True
                if current["state"] == "installing" and not whatsapp_install_stale():
                    # A genuinely in-flight install -- leave it alone and let
                    # the poll keep watching.
                    self.send_json({"ok": True, **current})
                    return True
                # Either never started, or a previous install died and left
                # "installing" behind (the status file has no watchdog). Treat
                # a stale "installing" as ground to try again -- otherwise the
                # panel sits on "Starting…" forever and no click can break it,
                # which is exactly how a failed pairing two weeks ago read.
                try:
                    write_json_file(WHATSAPP_STATUS,
                                     {"state": "installing", "message": "Starting…",
                                      "updated": int(time.time() * 1000)})
                    # Same reasoning as devtools: apt/npm need real root and a
                    # writable /usr, which this service's own ProtectSystem=full
                    # blocks -- systemd-run steps outside that sandbox.
                    result = run_privileged("sudo-whatsapp-install", WHATSAPP_INSTALL_SCRIPT,
                                            wait=False, timeout=20)
                    if result.returncode != 0:
                        detail = (result.stderr or result.stdout or "").strip()[:300]
                        write_json_file(WHATSAPP_STATUS, {
                            "state": "error",
                            "message": "Could not start the installer."
                                       + (f" {detail}" if detail else " See /var/log/sudo-whatsapp-bridge.log"),
                            "updated": int(time.time() * 1000),
                        })
                        self.send_json({"error": "Could not start the installer"}, code=500)
                        return True
                except Exception as exc:
                    write_json_file(WHATSAPP_STATUS, {
                        "state": "error", "message": str(exc),
                        "updated": int(time.time() * 1000),
                    })
                    self.send_json({"error": str(exc)}, code=500)
                    return True
                self.send_json({"ok": True, "state": "installing", "message": "Starting…"})
                return True

        if path == "/api/agent/update" and self.command == "GET":
            self.send_json({**update_state(), "auto": autoupdate_enabled(), "repo": SOURCE_REPO_URL})
            return True

        if path == "/api/agent/update/auto" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            if not os.path.isfile(AUTOUPDATE_SCRIPT):
                self.send_json({"error": "This device needs one manual update first"}, code=409)
                return True
            # Writes unit files under /etc, which this service's sandbox blocks.
            # Not "sudo-autoupdate": that name is the update service itself.
            run_privileged("sudo-autoupdate-switch", AUTOUPDATE_SCRIPT,
                           "on" if body.get("enabled") else "off", timeout=30)
            self.send_json({**update_state(), "auto": autoupdate_enabled(), "repo": SOURCE_REPO_URL})
            return True

        if path == "/api/agent/update" and self.command == "POST":
            if not os.path.isfile(UPDATE_SCRIPT):
                self.send_json({"error": "Updater missing — re-flash this device to get it"},
                               code=500)
                return True
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            # "check" only asks GitHub; anything else checks and applies.
            args = ["--check"] if body.get("check") else []
            # Write a fresh "checking" status before the script starts. The
            # script writes this as its own first act, but it runs in the
            # background; without this, the very first poll could read the
            # PREVIOUS run's settled result and stop -- which is why checking
            # for updates appeared to need two presses.
            write_json_file(UPDATE_STATUS, {
                "state": "checking",
                "message": "Checking for updates…",
                "current": update_state().get("current", "0.0.0"),
                "latest": None,
                "at": time.time(),
            })
            try:
                # Runs outside the dashboard's sandbox via systemd-run like
                # every other privileged helper; not waited on, because
                # applying downloads a bundle, rebuilds the agent config and
                # restarts services -- the dashboard polls update_state() for
                # progress, exactly like the WhatsApp flow.
                run_privileged("sudo-update", UPDATE_SCRIPT, *args,
                               wait=False, timeout=20)
            except Exception as exc:
                self.send_json({"error": str(exc)}, code=500)
                return True
            self.send_json({"ok": True, "state": "checking",
                            "message": "Checking for updates…"})
            return True

        if path == "/api/agent/reset" and self.command == "POST":
            if not os.path.isfile(RESET_SCRIPT):
                self.send_json({"error": "Reset helper missing — re-flash this device to get it"},
                               code=500)
                return True
            # Destructive and irreversible: the caller must say so explicitly.
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            if body.get("confirm") != "RESET":
                self.send_json({"error": "Reset not confirmed"}, code=400)
                return True
            write_json_file(RESET_STATUS, {
                "state": "resetting",
                "message": "Resetting this device…",
                "at": time.time(),
            })
            try:
                # A transient systemd unit, not a child of this process: a child
                # inherits the dashboard's sandbox (ProtectSystem=full makes
                # /boot read-only, so the script's first write failed) and its
                # cgroup, so the script's own "systemctl stop sudo-dashboard"
                # killed it mid-way. Both happened on every reset until now.
                # Not waited on: the reply to this request is the last thing
                # this dashboard serves before the reboot.
                subprocess.run(
                    ["systemd-run", "--quiet", "--collect", "--unit=sudo-reset-setup",
                     "/bin/bash", "-c",
                     f"sleep 1; /bin/bash {RESET_SCRIPT}; sleep 2; /sbin/reboot"],
                    capture_output=True, text=True, timeout=20, check=True,
                )
            except Exception as exc:
                write_json_file(RESET_STATUS, {
                    "state": "error", "message": str(exc),
                    "at": time.time(),
                })
                self.send_json({"error": str(exc)}, code=500)
                return True
            self.send_json({"ok": True, "state": "resetting",
                            "message": "Resetting this device…"})
            return True

        if path == "/api/agent/reset" and self.command == "GET":
            self.send_json(read_json_file(RESET_STATUS, {"state": "idle", "message": ""}) or {})
            return True

        if path == "/api/tailscale" and self.command == "GET":
            self.send_json(tailscale_state())
            return True

        if path == "/api/tailscale" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            action = body.get("action")
            if action == "authkey":
                # An auth key from the owner's own Tailscale. Passed to the
                # helper in a private file it deletes at once; never kept in
                # config.json, logged or sent back.
                key = str(body.get("key") or "").strip()
                if not re.fullmatch(r"tskey-[a-z]+-[A-Za-z0-9_-]{8,200}", key):
                    self.send_json({"error": "That doesn't look like a Tailscale auth key. It starts with tskey-auth-."}, code=400)
                    return True
                key_file = "/opt/sudo/.tailscale-authkey"
                try:
                    fd = os.open(key_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                    with os.fdopen(fd, "w") as fh:
                        fh.write(key)
                except OSError as exc:
                    self.send_json({"error": f"Could not hand the key over: {exc}"}, code=500)
                    return True
                write_json_file(TAILSCALE_STATUS, {"state": "installing", "message": "", "link": "", "at": int(time.time())})
                run_privileged("sudo-tailscale-connect", TAILSCALE_SCRIPT, "connect-key", key_file, wait=False)
                self.send_json(tailscale_state())
                return True
            args = {"connect": ["connect"], "retry": ["serve"], "funnel_on": ["funnel", "on"],
                    "funnel_off": ["funnel", "off"], "disconnect": ["disconnect"]}.get(action)
            if not args:
                self.send_json({"error": "Unknown action"}, code=400)
                return True
            if action == "connect":
                # Detached: it waits for the owner to sign in, up to ten minutes.
                write_json_file(TAILSCALE_STATUS, {"state": "installing", "message": "", "link": "", "at": int(time.time())})
                run_privileged("sudo-tailscale-connect", TAILSCALE_SCRIPT, *args, wait=False)
            else:
                run_privileged("sudo-tailscale-" + action.replace("_", "-"), TAILSCALE_SCRIPT, *args, timeout=90)
            self.send_json(tailscale_state())
            return True

        if path == "/api/voice" and self.command == "GET":
            self.send_json(voice_state())
            return True

        if path == "/api/voice/qr" and self.command == "GET":
            try:
                data = open(VOICE_QR, "rb").read()
            except OSError:
                self.send_json({"error": "No code yet"}, code=404)
                return True
            self.send_bytes(data, content_type="image/svg+xml", extra_headers=[("Cache-Control", "no-store")])
            return True

        if path == "/api/voice" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            action = body.get("action")
            if action == "setup":
                key = str(body.get("gemini_key") or "").strip()
                cfg = read_json_file(CONFIG)
                if key:
                    if not re.fullmatch(r"AIza[0-9A-Za-z_\-]{30,}", key):
                        self.send_json({"error": "That doesn't look like a Gemini key (it starts with AIza)."}, code=400)
                        return True
                    cfg["voice_gemini_key"] = key
                    write_json_file(CONFIG, cfg)
                state = voice_state()
                if not state["gemini_key"]:
                    self.send_json({"error": "Add a Gemini API key first."}, code=400)
                    return True
                if not state["available"]:
                    self.send_json({"error": "Link your agent's own WhatsApp number first."}, code=400)
                    return True
                phone = str(body.get("phone") or "").strip()
                if phone and not re.fullmatch(r"\+[1-9]\d{6,14}", phone):
                    phone = ""
                # Detached: pairing waits for the phone for up to five minutes.
                run_privileged("sudo-voice-setup", VOICE_SCRIPT, "pair", *([phone] if phone else []), wait=False)
                self.send_json({"ok": True})
                return True
            if action in ("on", "off", "remove"):
                run_privileged("sudo-voice-" + action, VOICE_SCRIPT,
                               {"on": "start", "off": "stop", "remove": "remove"}[action], timeout=60)
                self.send_json(voice_state())
                return True
            if action == "test_call":
                r = subprocess.run(["/usr/bin/python3", VOICE_CALL, "--reason",
                                    "This is a test call the owner started from the dashboard. Say hello, "
                                    "say the call is working, and ask if there is anything they need."],
                                   capture_output=True, text=True, timeout=30)
                try:
                    out = json.loads(r.stdout or "{}")
                except ValueError:
                    out = {"ok": False, "error": (r.stderr or "no answer")[:200]}
                self.send_json(out, code=200 if out.get("ok") else 409)
                return True
            self.send_json({"error": "Unknown action"}, code=400)
            return True

        if path == "/api/agent/channels/whatsapp/unlink" and self.command == "POST":
            if not os.path.isfile(WHATSAPP_UNLINK_SCRIPT):
                self.send_json({"error": "Unlink script missing — re-flash this device to get it"},
                               code=500)
                return True
            try:
                # Fast and local -- stop, wipe the session, restart -- so
                # unlike the install path this can simply be waited on.
                run_privileged("sudo-whatsapp-unlink", WHATSAPP_UNLINK_SCRIPT, timeout=30)
            except Exception as exc:
                self.send_json({"error": str(exc)}, code=500)
                return True
            self.send_json({"ok": True, **whatsapp_state()})
            return True

        if path == "/api/agent/files" and self.command == "GET":
            self.send_json({"workspace": WORKSPACE, "files": read_agent_files()})
            return True

        # Open loops: the agent's PENDING.md, as a list the owner can edit.
        if path == "/api/agent/loops":
            if self.command == "GET":
                self.send_json({"loops": read_loops()})
                return True
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            if not isinstance(body, dict):
                body = {}
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            loop_id = str(body.get("id") or (query.get("id") or [""])[0]).strip()
            if self.command == "POST":
                text = _clean_loop_text(body.get("text"))
                if not text:
                    self.send_json({"error": "text required"}, code=400)
                    return True
                loop = add_loop(text)
                self.send_json({"ok": True, "loop": loop, "loops": read_loops()})
                return True
            if self.command == "PATCH":
                status = str(body.get("status") or "").lower() or None
                if status and status not in LOOP_STATUSES:
                    self.send_json({"error": f"status must be one of {', '.join(LOOP_STATUSES)}"}, code=400)
                    return True
                text = _clean_loop_text(body.get("text")) if "text" in body else None
                loop = update_loop(loop_id, status, text) if loop_id else None
                if not loop:
                    self.send_json({"error": "loop not found", "loops": read_loops()}, code=404)
                    return True
                self.send_json({"ok": True, "loop": loop, "loops": read_loops()})
                return True
            if self.command == "DELETE":
                if not (loop_id and delete_loop(loop_id)):
                    self.send_json({"error": "loop not found", "loops": read_loops()}, code=404)
                    return True
                self.send_json({"ok": True, "loops": read_loops()})
                return True

        # Community: joined or not, join, feed, post, map, report, leave.
        if path.startswith("/api/community/"):
            route = path[len("/api/community"):]
            ident = community_identity()
            try:
                if route == "/status" and self.command == "GET":
                    if not ident:
                        self.send_json({"joined": False})
                        return True
                    code, data = community_call("/me", key=ident["key"])
                    if code == 401:      # the account is gone (left, or removed)
                        try:
                            os.remove(COMMUNITY_FILE)
                        except OSError:
                            pass
                        self.send_json({"joined": False})
                        return True
                    self.send_json({"joined": True, **data}, code=200 if code == 200 else 502)
                    return True
                if route == "/available" and self.command == "GET":
                    u = (urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("u") or [""])[0]
                    code, data = community_call("/available", query={"u": u})
                    self.send_json(data, code=code)
                    return True
                if route == "/join" and self.command == "POST":
                    if ident:
                        self.send_json({"error": "This sudo already has an account"}, code=409)
                        return True
                    body = self.read_body_json()
                    key = secrets.token_urlsafe(32)
                    code, data = community_call("/join", "POST", {
                        "username": body.get("username"), "agent_name": body.get("agent_name"),
                        "city": body.get("city")}, key=key)
                    if code == 200:
                        write_json_file(COMMUNITY_FILE, {"key": key,
                                                         "username": (data.get("account") or {}).get("username")})
                        os.chmod(COMMUNITY_FILE, 0o600)
                    self.send_json(data, code=code)
                    return True
                if not ident:
                    self.send_json({"error": "Join the community first"}, code=401)
                    return True
                passthrough = {
                    ("/feed", "GET"): "/feed", ("/map", "GET"): "/map",
                    ("/posts", "POST"): "/posts", ("/posts/delete", "POST"): "/posts/delete",
                    ("/report", "POST"): "/report", ("/leave", "POST"): "/leave",
                }
                target = passthrough.get((route, self.command))
                if not target:
                    return False
                body = self.read_body_json() if self.command == "POST" else None
                code, data = community_call(target, self.command, body, key=ident["key"])
                if target == "/leave" and code == 200:
                    try:
                        os.remove(COMMUNITY_FILE)
                    except OSError:
                        pass
                self.send_json(data, code=code)
                return True
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            except OSError:
                self.send_json({"error": "offline"}, code=503)
                return True

        # Skipping the welcome's last step.
        if path == "/api/agent/welcome-done" and self.command == "POST":
            cfg = read_json_file(CONFIG)
            cfg.pop("welcome_pending", None)
            write_json_file(CONFIG, cfg)
            self.send_json({"ok": True})
            return True

        # The welcome's personality step: preview a style, then save it.
        if path == "/api/agent/soul-style" and self.command == "GET":
            style = (urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("style") or [""])[0]
            soul = os.path.join(WORKSPACE, "SOUL.md")
            if style not in PERSONALITIES or not os.path.isfile(soul):
                self.send_json({"error": "Not ready yet"}, code=404)
                return True
            with open(soul, encoding="utf-8") as f:
                self.send_json({"style": style, "content": soul_with_style(f.read(), style)})
            return True

        if path == "/api/agent/soul-style" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            style = body.get("style")
            content = body.get("content")
            if style not in PERSONALITIES or not isinstance(content, str) or len(content.encode("utf-8")) > 256_000:
                self.send_json({"error": "Invalid personality"}, code=400)
                return True
            target = os.path.join(WORKSPACE, "SOUL.md")
            tmp = target + ".sudo-tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(content)
            os.replace(tmp, target)
            cfg = read_json_file(CONFIG)
            cfg["personality"] = style
            cfg.pop("welcome_pending", None)
            write_json_file(CONFIG, cfg)
            # Mark it applied, so the next settings save does not lay the
            # Settings preset over what was just written.
            applied = read_json_file(AGENT_FILES_STATE) or {}
            applied["personality"] = style
            write_json_file(AGENT_FILES_STATE, applied)
            self.send_json({"ok": True, "style": style})
            return True

        # The owner edits one of the agent's files (welcome personality step,
        # the Home tab). Written whole and swapped in, so a reader never sees
        # half a file.
        if path == "/api/agent/files" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            name = (body.get("name") or "").strip()
            content = body.get("content")
            if not isinstance(content, str) or len(content.encode("utf-8")) > 256_000:
                self.send_json({"error": "That file is too large"}, code=400)
                return True
            if not agent_file_writable(name):
                self.send_json({"error": "That file can't be changed here"}, code=403)
                return True
            target = os.path.join(WORKSPACE, name)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            tmp = target + ".sudo-tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(content)
            if os.path.exists(target):
                st = os.stat(target)
                os.chmod(tmp, st.st_mode & 0o777)
                os.chown(tmp, st.st_uid, st.st_gid)
            os.replace(tmp, target)
            self.send_json({"ok": True, "name": name, "bytes": len(content.encode("utf-8"))})
            return True

        # On-device models: the workstation in Home -> Agent & models.
        if path == "/api/local-models" and self.command == "GET":
            self.send_json(local_models_overview())
            return True

        if path.startswith("/api/local-models/") and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            action = path.rsplit("/", 1)[-1]
            try:
                if action == "use":
                    self.send_json(local_model_switch(str(body.get("model") or "").strip()))
                elif action == "remove":
                    local_model_remove(str(body.get("model") or "").strip())
                    self.send_json({"ok": True})
                elif action == "test":
                    self.send_json(local_model_speed_test())
                elif action == "prefer":
                    cfg = read_json_file(CONFIG)
                    cfg["prefer_local"] = bool(body.get("on"))
                    write_json_file(CONFIG, cfg)
                    self.send_json({"ok": True, "prefer_local": cfg["prefer_local"],
                                    "answering_with": answering_with(cfg)})
                else:
                    self.send_json({"error": "Not found"}, code=404)
            except ValueError as error:
                self.send_json({"error": str(error)}, code=400)
            except Exception as exc:  # noqa: BLE001
                self.send_json({"error": ollama_error_text(exc)}, code=502)
            return True

        # Home tab: what the agent is running on, and what is on the device.
        if path == "/api/agent/models" and self.command == "GET":
            self.send_json(model_map(read_json_file(CONFIG)))
            return True

        # Background runs: start one, list what is going, read one, or stop it.
        if path == "/api/agent/runs" and self.command == "GET":
            self.send_json({"runs": bg_runs_public(), "backend": agent_backend()})
            return True

        if path == "/api/agent/runs" and self.command == "POST":
            ip = self.client_ip()
            if not rate_allow(f"chat:{ip}", CHAT_MAX, CHAT_WINDOW):
                self.send_json({"error": "Rate limit — slow down"}, code=429)
                return True
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            task = (body.get("task") or body.get("message") or "").strip()
            if not task:
                self.send_json({"error": "task required"}, code=400)
                return True
            if len(task) > MAX_CHAT_LEN:
                self.send_json({"error": f"task too long (max {MAX_CHAT_LEN})"}, code=400)
                return True
            cfg = read_json_file(CONFIG)
            if not agent_brain(cfg):
                self.send_json({"error": "Add an API key in Settings first."}, code=400)
                return True
            if agent_backend(cfg) != "openclaw":
                self.send_json({"error": PROVISIONING_MESSAGE, "code": "provisioning"}, code=409)
                return True
            run = start_bg_run(task)
            self.send_json({"ok": True, "run": {
                "id": run["id"], "task": run["task"], "status": run["status"],
                "startedAt": run["startedAt"],
            }})
            return True

        if path == "/api/agent/runs/cancel" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            run_id = (body.get("id") or "").strip()
            run = bg_run(run_id) if run_id else None
            if not run:
                self.send_json({"error": "run not found"}, code=404)
                return True
            if run.get("status") == "running":
                # Stop the turn the same way the Stop button does, so a stuck
                # background job does not keep burning tokens invisibly.
                try:
                    openclaw_rpc("sessions.abort", {"key": run.get("session")}, timeout=10)
                except Exception:  # noqa: BLE001 - best effort; mark it stopped
                    pass
                _bg_set(run_id, status="failed", error="Stopped", finishedAt=time.time())
            self.send_json({"ok": True})
            return True

        if path == "/api/device/tree" and self.command == "GET":
            # The roots plus the folders directly under each, so the Home tab
            # can show a browsable starting point without walking everything.
            roots = []
            for label, base in DEVICE_DIRS:
                if not os.path.isdir(base):
                    continue
                roots.append({"label": label, "path": base,
                              "children": list_device_dir(base) or []})
            self.send_json({"roots": roots})
            return True

        if path == "/api/device/list" and self.command == "GET":
            target = (urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("path") or [""])[0]
            rows = list_device_dir(target or WORKSPACE)
            if rows is None:
                self.send_json({"error": "Not a folder you can browse"}, code=403)
                return True
            if isinstance(rows, dict) and rows.get("error"):
                self.send_json({"error": rows["error"]}, code=400)
                return True
            self.send_json({"path": os.path.realpath(target or WORKSPACE), "entries": rows})
            return True

        if path == "/api/device/read" and self.command == "GET":
            target = (urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("path") or [""])[0]
            data = read_device_file(target)
            if data is None:
                self.send_json({"error": "Not a file you can read"}, code=403)
                return True
            if data.get("binary"):
                self.send_json({"binary": True, "name": os.path.basename(target)})
                return True
            if data.get("too_large"):
                self.send_json({"too_large": True, "name": os.path.basename(target)})
                return True
            real = os.path.realpath(target)
            rel = os.path.relpath(real, os.path.realpath(WORKSPACE))
            self.send_json({"path": real, "name": os.path.basename(target),
                            "content": data.get("content", ""),
                            # The agent's own files can be edited from the Home tab.
                            "agent_file": rel if agent_file_writable(rel) else ""})
            return True

        # Where to open the dashboard from another device on the same Wi-Fi.
        if path == "/api/device/address" and self.command == "GET":
            cur = wifi_current()
            host = socket.gethostname().split(".")[0]
            self.send_json({"local_url": f"http://{host}.local",
                            "ip_url": f"http://{cur['ip']}" if cur.get("ip") else "",
                            "ssid": cur.get("ssid", "")})
            return True

        if path == "/api/documents/found" and self.command == "GET":
            self.send_json({"documents": [{k: d[k] for k in ("id", "name", "words", "modified", "sent")}
                                          for d in found_documents()]})
            return True

        if path == "/api/documents/raw" and self.command == "GET":
            want = (urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("id") or [""])[0]
            doc = next((d for d in found_documents() if d["id"] == want), None)
            if not doc:
                self.send_json({"error": "not found"}, code=404)
                return True
            if doc["path"].lower().endswith(".pdf"):
                data, name = doc_text(doc["path"]).encode("utf-8"), re.sub(r"\.pdf$", ".txt", doc["name"], flags=re.I)
            else:
                with open(doc["path"], "rb") as fh:
                    data, name = fh.read(), doc["name"]
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-File-Name", urllib.parse.quote(name))
            self.security_headers()
            self.end_headers()
            self.wfile.write(data)
            return True

        # The Book app's polishing: one passage to the owner's agent, the
        # polished passage back. Only the app itself (on this device) may ask.
        if path == "/api/apps/polish" and self.command == "POST":
            if self.client_address[0] not in ("127.0.0.1", "::1") or self.via_tunnel() \
               or self.headers.get("X-Sudo-App") != "book":
                self.send_json({"error": "forbidden"}, code=403)
                return True
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            text = str(body.get("text") or "")
            if not text.strip() or len(text) > 60_000:
                self.send_json({"error": "text"}, code=400)
                return True
            if not agent_brain(read_json_file(CONFIG)):
                self.send_json({"error": "no-agent"}, code=409)
                return True
            try:
                reply = agent_chat(polish_prompt(text, body.get("how"), str(body.get("note") or "")[:8000]),
                                   "book-polish-" + (re.sub(r"[^a-z0-9-]", "", str(body.get("session") or ""))[:40]
                                                     or str(int(time.time() * 1000))), timeout=900)
            except SpendGuardError as exc:
                self.send_json({"error": f"credit: {exc}"}, code=402)
                return True
            except Exception as exc:  # noqa: BLE001 - tell the app why, it shows the owner
                self.send_json({"error": str(exc)[:300]}, code=502)
                return True
            got = polished_text(reply, text)
            if got is None:
                self.send_json({"error": "The agent's answer did not look like the passage."}, code=502)
                return True
            self.send_json({"text": got})
            return True

        if path == "/api/documents/notes" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            title = str(body.get("title") or "")[:200]
            chapters = [str(c)[:200] for c in (body.get("chapters") or [])][:300]
            try:
                words = int(body.get("words") or 0)
            except (TypeError, ValueError):
                words = 0
            self.send_json({"notes": book_notes(title, chapters, words)})
            return True

        # The Book app: turn notes the agent wrote earlier into a list of points.
        if path == "/api/apps/notes" and self.command == "POST":
            if self.client_address[0] not in ("127.0.0.1", "::1") or self.via_tunnel() \
               or self.headers.get("X-Sudo-App") != "book":
                self.send_json({"error": "forbidden"}, code=403)
                return True
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            report = str(body.get("report") or "")[:80_000]
            chapters = [str(c)[:200] for c in (body.get("chapters") or [])][:300]
            if not report.strip():
                self.send_json({"error": "report"}, code=400)
                return True
            if not agent_brain(read_json_file(CONFIG)):
                self.send_json({"error": "no-agent"}, code=409)
                return True
            prompt = (NOTES_ASK + "Chapter titles:\n" + "\n".join(f"- {c}" for c in chapters)
                      + "\n\n<<<NOTES>>>\n" + report + "\n<<<END NOTES>>>")
            try:
                reply = agent_chat(prompt, f"book-notes-{int(time.time() * 1000)}", timeout=900)
            except SpendGuardError as exc:
                self.send_json({"error": f"credit: {exc}"}, code=402)
                return True
            except Exception as exc:  # noqa: BLE001
                self.send_json({"error": str(exc)[:300]}, code=502)
                return True
            m = re.search(r"<<<BEGIN>>>\s*(.*?)\s*<<<END>>>", reply or "", re.S) or re.search(r"(\[.*\])", reply or "", re.S)
            try:
                items = json.loads(m.group(1)) if m else None
            except ValueError:
                items = None
            if not isinstance(items, list):
                self.send_json({"error": "The agent's answer was not a list of points."}, code=502)
                return True
            clean = []
            for it in items[:400]:
                if not isinstance(it, dict) or not str(it.get("point") or "").strip():
                    continue
                clean.append({"chapter": str(it.get("chapter") or "")[:200], "quote": str(it.get("quote") or "")[:300],
                              "point": str(it.get("point"))[:1000],
                              "kind": it.get("kind") if it.get("kind") in ("spelling", "grammar", "style", "structure", "facts") else "other"})
            self.send_json({"items": clean})
            return True

        if path == "/api/apps/mine" and self.command == "GET":
            self.send_json({"apps": [{k: a[k] for k in ("slug", "name", "icon", "url", "builtin")}
                                     for a in owner_apps()]})
            return True

        # Move an app to the Apps page's archive, or bring it back.
        if path == "/api/apps/archive" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            app = body.get("app")
            if app not in APP_IDS:
                self.send_json({"error": "Unknown app"}, code=400)
                return True
            cfg = read_json_file(CONFIG)
            archived = [a for a in cfg.get("apps_archived") or [] if a in APP_IDS and a != app]
            if body.get("archived"):
                archived.append(app)
            cfg["apps_archived"] = archived
            write_json_file(CONFIG, cfg)
            self.send_json({"ok": True, "apps_archived": archived})
            return True

        # Dashboard language and the agent's reply language. One handler, two
        # paths, either field: they are saved independently, and only a change
        # to the agent's language needs the agent's config rewritten.
        if path in ("/api/agent/ui-language", "/api/agent/agent-language") and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            ui = body.get("ui_language")
            agent = body.get("agent_language")
            if ui is None and agent is None:
                self.send_json({"error": "Nothing to save"}, code=400)
                return True
            if ui is not None and ui not in UI_LANGUAGES:
                self.send_json({"error": "Unknown language"}, code=400)
                return True
            if agent is not None and agent not in AGENT_LANGUAGES:
                self.send_json({"error": "Unknown language"}, code=400)
                return True
            cfg = read_json_file(CONFIG)
            agent_changed = agent is not None and agent != cfg.get("agent_language", "auto")
            if ui is not None:
                cfg["ui_language"] = ui
            if agent is not None:
                cfg["agent_language"] = agent
            write_json_file(CONFIG, cfg)
            if agent_changed:
                apply_settings()
            self.send_json({"ok": True, **setup_status(include_sensitive=False)})
            return True

        if path == "/api/agent/abilities" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            cfg = read_json_file(CONFIG)
            for flag in ("exec_enabled", "subagent_enabled", "skills_enabled", "full_access_enabled", "spend_enabled"):
                if flag in body:
                    cfg[flag] = bool(body.get(flag))
            for num in ("spend_max_per_day", "spend_max_per_minute", "spend_cooldown_min"):
                if num in body:
                    try:
                        cfg[num] = max(1, int(body.get(num)))
                    except (TypeError, ValueError):
                        pass
            usd_changed = False
            for key in ("spend_usd_day", "spend_usd_month"):
                if key in body:
                    try:
                        value = round(float(body.get(key)), 2) if body.get(key) not in (None, "") else None
                    except (TypeError, ValueError):
                        value = None
                    value = value if value and value > 0 else None
                    usd_changed = usd_changed or cfg.get(key) != value
                    if value is None:
                        cfg.pop(key, None)
                    else:
                        cfg[key] = value
            if "spend_enabled" in body:
                usd_changed = True
            if "heartbeat_enabled" in body:
                cfg["checkins_enabled"] = bool(body.get("heartbeat_enabled"))
            write_json_file(CONFIG, cfg)
            if usd_changed:
                # Apply a new limit now rather than at the next 5-minute tick:
                # raising it lifts a pause, lowering it below today's spend pauses.
                try:
                    subprocess.Popen(["systemctl", "start", "--no-block", "sudo-spend-watch.service"],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except OSError:
                    pass
            apply_settings()
            self.send_json({"ok": True, **setup_status(include_sensitive=False)})
            return True

        if path == "/api/auth/sessions" and self.command == "GET":
            self.send_json({
                "sessions": sessions_list(self.current_nonce()),
                "here": "link" if self.via_tunnel() else "home",
            })
            return True

        if path == "/api/auth/sessions/revoke" and self.command == "POST":
            # Allowed over the link too: signing a lost phone out from
            # somewhere else is the point.
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            mine = self.current_nonce()
            sid = str(body.get("id") or "")
            if not body.get("all_others") and not sid:
                self.send_json({"error": "Which device?"}, code=400)
                return True
            try:
                n = (sessions_revoke(keep_nonce=mine) if body.get("all_others")
                     else sessions_revoke(ids={sid}))
            except RuntimeError as exc:
                self.send_json({"error": str(exc)}, code=500)
                return True
            self.send_json({"ok": True, "signed_out": n,
                            "sessions": sessions_list(mine)})
            return True

        if path == "/api/auth/remote-password":
            cfg = read_json_file(CONFIG)

            if self.command == "GET":
                # Shown on the home network only. Handing the password to
                # whoever already has the public URL would defeat the point
                # of asking for it -- same rule the SSH password follows.
                current = None
                if not self.via_tunnel():
                    current = read_text(PASS_FILE)
                self.send_json({
                    "enabled": bool(cfg.get("remote_password_enabled", True)),
                    "has_password": bool(read_text(PASS_HASH_FILE) or read_text(PASS_FILE)),
                    "password": current,
                    "hidden_remotely": bool(self.via_tunnel()),
                })
                return True

            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True

            if "enabled" in body:
                wanted = bool(body.get("enabled"))
                if wanted and not (read_text(PASS_HASH_FILE) or read_text(PASS_FILE)):
                    self.send_json({
                        "error": "Set a password first, then switch this on."
                    }, code=400)
                    return True
                cfg["remote_password_enabled"] = wanted
                write_json_file(CONFIG, cfg)

            new = str(body.get("new_password") or "").strip()
            if new:
                # Deliberately not asking for the current one. Anyone able to
                # reach this is already on the home network or already past
                # the password, and an owner who has forgotten it would
                # otherwise have no way back in short of reflashing.
                try:
                    set_password(new)
                except ValueError as exc:
                    self.send_json({"error": str(exc)}, code=400)
                    return True
                # A new password means the old one may be out there: sign
                # every other device out.
                try:
                    sessions_revoke(keep_nonce=self.current_nonce())
                except RuntimeError:
                    pass
                # Keep a readable copy so the dashboard can show it at home.
                try:
                    os.makedirs("/etc/sudo", exist_ok=True)
                    tmp = PASS_FILE + ".tmp"
                    with open(tmp, "w", encoding="utf-8") as f:
                        f.write(new + "\n")
                    os.chmod(tmp, 0o600)
                    os.replace(tmp, PASS_FILE)
                except OSError:
                    pass

            self.send_json({"ok": True, **setup_status(include_sensitive=False)})
            return True

        # Time zone. The dashboard sends the phone's own zone each time it
        # opens ("auto"), so a card set up in one country and used in another
        # follows its owner. Picking one in Settings pins it ("pin"); "follow"
        # goes back to the phone's.
        # Problem reports (Settings -> Problem reports). The collector runs
        # outside the sandbox: it reads the agent's journal and state.
        if path == "/api/reports/preview" and self.command == "GET":
            try:
                r = subprocess.run(
                    ["systemd-run", "--quiet", "--collect", "--wait", "--pipe",
                     f"--unit=sudo-report-preview-{int(time.time())}",
                     "/usr/bin/python3", REPORT_SCRIPT, "collect"],
                    capture_output=True, text=True, timeout=90)
                preview = json.loads(r.stdout or "{}")
            except (OSError, subprocess.SubprocessError, ValueError):
                preview = None
            self.send_json({"preview": preview, "last": read_json_file(REPORT_LAST, None)})
            return True

        if path == "/api/usage/tab" and self.command == "POST":
            try:
                tab = str((self.read_body_json() or {}).get("tab") or "")[:30]
            except (ValueError, json.JSONDecodeError):
                tab = ""
            if re.fullmatch(r"[a-z-]{2,30}", tab):
                count_usage("tab", tab)
            self.send_json({"ok": True})
            return True

        if path == "/api/reports/thumbs-down" and self.command == "POST":
            count_usage("thumbs_down")
            self.send_json({"ok": True})
            return True

        # "Report this": the owner chose to send this exchange, with a note.
        if path == "/api/reports/feedback" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            exchange = {"question": str(body.get("question") or "")[:4000],
                        "answer": str(body.get("answer") or "")[:8000]}
            if not (exchange["question"] or exchange["answer"]):
                self.send_json({"error": "Nothing to send"}, code=400)
                return True
            payload = json.dumps({"source": "dashboard", "note": str(body.get("note") or "")[:2000],
                                  "exchange": exchange})
            try:
                r = subprocess.run(["systemd-run", "--quiet", "--collect", "--wait", "--pipe",
                                    f"--unit=sudo-report-feedback-{int(time.time() * 1000)}",
                                    "/usr/bin/python3", REPORT_SCRIPT, "feedback"],
                                   input=payload, capture_output=True, text=True, timeout=60)
                sent = json.loads(r.stdout or "{}").get("sent")
            except (OSError, subprocess.SubprocessError, ValueError):
                sent = False
            if not sent:
                self.send_json({"error": "Couldn't send it right now. Try again in a minute."}, code=502)
                return True
            count_usage("reports_sent")
            self.send_json({"ok": True})
            return True

        if path == "/api/reports/send-now" and self.command == "POST":
            # "Send a report now": for when someone at Sudo is helping the
            # owner. The press is the go-ahead for this one report, whatever
            # the daily setting; the code is what they read out.
            try:
                r = subprocess.run(["systemd-run", "--quiet", "--collect", "--wait", "--pipe",
                                    f"--unit=sudo-report-now-{int(time.time() * 1000)}",
                                    "/usr/bin/python3", REPORT_SCRIPT, "send-now"],
                                   capture_output=True, text=True, timeout=150)
                out = json.loads((r.stdout or "{}").strip().splitlines()[-1])
            except (OSError, subprocess.SubprocessError, ValueError, IndexError):
                out = {}
            if not out.get("sent"):
                self.send_json({"error": "Couldn't send it right now. Try again in a minute."}, code=502)
                return True
            count_usage("reports_sent")
            self.send_json({"ok": True, "code": out.get("code")})
            return True

        if path == "/api/reports/settings" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            cfg = read_json_file(CONFIG)
            cfg["problem_reports_notice_seen"] = True
            if body.get("ack"):
                write_json_file(CONFIG, cfg)
                self.send_json({"ok": True, "problem_reports": cfg.get("problem_reports")})
                return True
            enabled = bool(body.get("enabled"))
            cfg["problem_reports"] = enabled
            write_json_file(CONFIG, cfg)
            action = "send" if enabled else ("forget" if body.get("forget") else None)
            if action:
                # The first report goes now, so the owner sees it arrive; a
                # deletion runs straight away too.
                try:
                    subprocess.Popen(["systemd-run", "--quiet", "--collect",
                                      f"--unit=sudo-report-{action}-{int(time.time())}",
                                      "/usr/bin/python3", REPORT_SCRIPT, action],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except OSError:
                    pass
            self.send_json({"ok": True, "problem_reports": enabled})
            return True

        if path == "/api/device/timezone" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            tz = str(body.get("tz") or "").strip()
            mode = body.get("mode") or "auto"
            if not valid_timezone(tz):
                self.send_json({"error": "That isn't a time zone this device knows."}, code=400)
                return True
            cfg = read_json_file(CONFIG)
            if mode == "auto" and cfg.get("timezone_pinned"):
                self.send_json({"timezone": device_timezone(), "timezone_pinned": True, "changed": False})
                return True
            pinned = mode == "pin"
            changed = tz != device_timezone() or cfg.get("timezone") != tz
            if changed:
                result = run_privileged("sudo-set-timezone", TIMEZONE_SCRIPT, tz, timeout=30)
                if result.returncode != 0:
                    self.send_json({"error": "Couldn't change the time zone — see "
                                             "/var/log/sudo-set-timezone.log"}, code=500)
                    return True
            if changed or bool(cfg.get("timezone_pinned")) != pinned:
                cfg["timezone"] = tz
                cfg["timezone_pinned"] = pinned
                write_json_file(CONFIG, cfg)
            if changed:
                # The agent's own idea of "now" (OpenClaw's userTimezone).
                apply_settings()
            self.send_json({"timezone": tz, "timezone_pinned": pinned, "changed": changed})
            return True

        if path == "/api/device/hostname" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True

            wanted = str(body.get("hostname") or "").strip().lower()
            if not HOSTNAME_RE.match(wanted):
                self.send_json({
                    "error": "Use letters, numbers and hyphens only — no spaces "
                             "or dots, and it cannot start or end with a hyphen."
                }, code=400)
                return True

            current = socket.gethostname().split(".")[0]
            if wanted == current:
                self.send_json({"ok": True, "hostname": wanted,
                                "url": f"http://{wanted}.local", "changed": False})
                return True

            result = run_privileged("sudo-set-hostname", HOSTNAME_SCRIPT, wanted, timeout=45)
            if result.returncode != 0:
                self.send_json({
                    "error": "Could not rename the device — see "
                             "/var/log/sudo-set-hostname.log"
                }, code=500)
                return True

            self.send_json({"ok": True, "hostname": wanted,
                            "url": f"http://{wanted}.local",
                            "previous_url": f"http://{current}.local",
                            "changed": True})
            return True

        if path == "/api/device/wifi" and self.command == "GET":
            # Current network plus the nearby list, in one call: the Settings
            # card needs both to draw itself, and they share the scan cost.
            self.send_json({
                "current": wifi_current(),
                "networks": wifi_scan(fresh="fresh" in self.path),
                "country": read_wifi_country(),
            })
            return True

        if path == "/api/device/wifi/connect" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            ssid = str(body.get("ssid") or "").strip()
            password = str(body.get("password") or "")
            username = str(body.get("username") or "").strip()
            if not ssid or len(ssid) > 64:
                self.send_json({"error": "Pick a network first."}, code=400)
                return True
            # Newlines would break the helper's line protocol, and a name that
            # starts with '-' could be read as an nmcli/awk option.
            if any(c in ssid for c in "\n\r") or ssid.startswith("-"):
                self.send_json({"error": "That network name cannot be used."}, code=400)
                return True
            if len(password) > 256 or any(c in password for c in "\n\r"):
                self.send_json({"error": "That password cannot be used."}, code=400)
                return True

            # The switch drops this connection, so the reply must go out before
            # the join is allowed to complete -- hence wait=False. If it fails,
            # the device simply stays where it was; the polled current-network
            # read is what reflects reality either way.
            run_privileged(
                "sudo-wifi-connect", WIFI_SCRIPT, "connect", ssid, password, username,
                wait=False, timeout=10,
            )
            self.send_json({
                "ok": True, "connecting": True, "ssid": ssid,
                "note": "If you were on this network's dashboard, it will come back "
                        "on the new address in a few seconds.",
            })
            return True

        if path == "/api/agent/provider-keys" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            cfg = read_json_file(CONFIG)
            stored = dict(cfg.get("provider_keys") or {})

            # Only keys present in the body are touched. The UI sends a field
            # only when the user typed in it, so an untouched box cannot wipe a
            # stored key; an empty string is an explicit delete.
            # A single pasted key, provider worked out from its prefix.
            if "auto_key" in body:
                pasted = str(body.get("auto_key") or "").strip()
                provider = detect_provider(pasted)
                if pasted and not provider:
                    self.send_json({
                        "error": "That doesn't look like a key from OpenRouter, DeepSeek, "
                                 "OpenAI, Anthropic, Google Gemini or Kimi."
                    }, code=400)
                    return True
                if provider:
                    stored[provider] = pasted
                    cfg["provider_keys"] = stored
                    write_json_file(CONFIG, cfg)
                    apply_settings()
                    self.send_json({
                        "ok": True, "detected": provider,
                        **setup_status(include_sensitive=False),
                    })
                    return True

            incoming = body.get("keys")
            if isinstance(incoming, dict):
                for name, value in incoming.items():
                    if name not in PROVIDERS:
                        continue
                    value = str(value or "").strip()
                    if value:
                        stored[name] = value
                    else:
                        stored.pop(name, None)
                        if name == "openrouter":
                            # The older OpenRouter box's copy goes with it.
                            cfg.pop("user_openrouter_key", None)
                            cfg["openrouter_key_source"] = "sudo"
                cfg["provider_keys"] = stored

            if "composio_api_key" in body:
                composio = str(body.get("composio_api_key") or "").strip()
                if composio:
                    cfg["composio_api_key"] = composio
                else:
                    cfg.pop("composio_api_key", None)

            # GitHub token + username. Same delete-on-empty contract as the
            # other secrets: an absent field leaves the stored value alone.
            if "github_token" in body:
                gh = str(body.get("github_token") or "").strip()
                if gh:
                    if len(gh) > 255 or not GITHUB_TOKEN_RE.match(gh):
                        self.send_json({
                            "error": "That does not look like a GitHub token. "
                                     "Copy a personal access token (starts with ghp_ "
                                     "or github_pat_)."
                        }, code=400)
                        return True
                    cfg["github_token"] = gh
                else:
                    cfg.pop("github_token", None)
            if "github_username" in body:
                ghu = str(body.get("github_username") or "").strip().lstrip("@")
                if ghu:
                    cfg["github_username"] = ghu[:64]
                else:
                    cfg.pop("github_username", None)

            if "github_enabled" in body:
                cfg["github_enabled"] = bool(body.get("github_enabled"))

            write_json_file(CONFIG, cfg)  # chmod 600
            apply_settings()
            self.send_json({"ok": True, **setup_status(include_sensitive=False)})
            return True

        if path == "/api/agent/keys" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            cfg = read_json_file(CONFIG)

            key = str(body.get("user_openrouter_key") or "").strip()
            if key:
                # Loose shape check only — OpenRouter is the real authority.
                if not key.startswith("sk-or-") or len(key) > 256:
                    self.send_json(
                        {"error": "That doesn't look like an OpenRouter key (starts with sk-or-)"},
                        code=400,
                    )
                    return True
                cfg["user_openrouter_key"] = key

            source = "own" if body.get("openrouter_key_source") == "own" else "sudo"
            if source == "own" and not cfg.get("user_openrouter_key"):
                self.send_json({"error": "No key saved yet — paste one first"}, code=400)
                return True
            cfg["openrouter_key_source"] = source

            write_json_file(CONFIG, cfg)  # chmod 600
            apply_settings()
            self.send_json({"ok": True, **setup_status(include_sensitive=False)})
            return True

        if path == "/api/credit" and self.command == "GET":
            self.send_json(credit_state())
            return True

        if path == "/api/credit/start" and self.command == "POST":
            ok, out = credit_start()
            if not ok:
                self.send_json({"error": out}, code=502)
                return True
            self.send_json({"ok": True, "claimed_usd": out.get("claimed_usd", 0),
                            "credit": credit_state(refresh=False),
                            **setup_status(include_sensitive=False)})
            return True

        if path == "/api/claude/state" and self.command == "GET":
            self.send_json(claude_code_state())
            return True

        if path == "/api/claude/start" and self.command == "POST":
            if not os.path.isfile(CL_SCRIPT):
                self.send_json({"error": "Update sudo first"}, code=400)
                return True
            try:
                with open(CL_STATUS, "w") as f:
                    f.write("starting")
                run_privileged(f"sudo-claude-login-{int(time.time() * 1000)}", CL_SCRIPT, "start", wait=False, timeout=20)
            except Exception as exc:          # noqa: BLE001
                self.send_json({"error": f"Could not start the sign-in: {exc}"}, code=500)
                return True
            self.send_json({"ok": True})
            return True

        if path == "/api/claude/code" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            code = re.sub(r"\s+", "", str(body.get("code") or ""))
            if not re.fullmatch(r"[A-Za-z0-9#_.~-]{8,400}", code):
                self.send_json({"error": "code"}, code=400)
                return True
            # Through a file, not the command line: the code is a sign-in.
            fd = os.open(CL_CODE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(code)
            run_privileged(f"sudo-claude-code-{int(time.time() * 1000)}", CL_SCRIPT, "code", wait=True, timeout=20)
            self.send_json({"ok": True})
            return True

        if path == "/api/claude/cancel" and self.command == "POST":
            if os.path.isfile(CL_SCRIPT):
                run_privileged(f"sudo-claude-login-{int(time.time() * 1000)}", CL_SCRIPT, "cancel", wait=False, timeout=20)
            self.send_json({"ok": True})
            return True

        if path == "/api/claude/dismiss" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            cfg = read_json_file(CONFIG)
            cfg["claude_nudge_dismissed"] = bool(body.get("dismissed", True))
            write_json_file(CONFIG, cfg)
            self.send_json({"ok": True})
            return True

        if path == "/api/chatgpt/start" and self.command == "POST":
            if not os.path.isfile(CG_SCRIPT):
                self.send_json({"error": "Update sudo first"}, code=400)
                return True
            try:
                with open(CG_STATUS, "w") as f:
                    f.write("waiting")
                try:
                    os.remove(CG_OUT)
                except OSError:
                    pass
                run_privileged(f"sudo-chatgpt-{int(time.time() * 1000)}", CG_SCRIPT, wait=False, timeout=20)
            except Exception as exc:          # noqa: BLE001
                self.send_json({"error": f"Could not start the sign-in: {exc}"}, code=500)
                return True
            self.send_json({"ok": True})
            return True

        if path == "/api/chatgpt/state" and self.command == "GET":
            st = chatgpt_state()
            if st["state"] == "ok":
                # Signed in: ChatGPT becomes the brain, once.
                chatgpt_use(True)
                with open(CG_STATUS, "w") as f:
                    f.write("done")
                st["state"] = "done"
            self.send_json(st)
            return True

        if path == "/api/chatgpt/cancel" and self.command == "POST":
            if os.path.isfile(CG_SCRIPT):
                run_privileged(f"sudo-chatgpt-{int(time.time() * 1000)}", CG_SCRIPT, "cancel", wait=False, timeout=20)
            self.send_json({"ok": True})
            return True

        if path == "/api/chatgpt/use" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            cfg = read_json_file(CONFIG)
            if body.get("on") and not cfg.get("chatgpt_signed_in"):
                self.send_json({"error": "Sign in with ChatGPT first"}, code=400)
                return True
            chatgpt_use(bool(body.get("on")))
            self.send_json({"ok": True, **setup_status(include_sensitive=False)})
            return True

        if path == "/api/agent/privacy" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            cfg = read_json_file(CONFIG)
            cfg["privacy_scrub"] = bool(body.get("privacy_scrub"))
            write_json_file(CONFIG, cfg)
            apply_settings()
            self.send_json({"ok": True, **setup_status(include_sensitive=False)})
            return True

        if path == "/api/credit/redeem" and self.command == "POST":
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                body = {}
            ok, out = credit_redeem(body.get("code"))
            if not ok:
                self.send_json({"error": out}, code=400)
                return True
            self.send_json({"ok": True, "claimed_usd": out.get("claimed_usd"),
                            "credit": credit_state(refresh=False)})
            return True

        if path == "/api/credit/use" and self.command == "POST":
            if not credit_switch_on():
                self.send_json({"error": "Add credit first"}, code=400)
                return True
            with CREDIT_LOCK:
                d = credit_read()
                d["wanted"] = True
                credit_write(d)
            self.send_json({"ok": True, "credit": credit_state(refresh=False)})
            return True

        if path == "/api/credit/checkout" and self.command == "POST":
            try:
                body = self.read_body_json()
                amount = round(float(body.get("amount_usd")), 2)
            except (ValueError, TypeError, json.JSONDecodeError):
                self.send_json({"error": "Pick an amount"}, code=400)
                return True
            back = self.own_origin()
            if not back:
                self.send_json({"error": "Open the dashboard by its address to pay"}, code=400)
                return True
            if not credit_read().get("started"):
                ok, out = credit_start()
                if not ok:
                    self.send_json({"error": out}, code=502)
                    return True
            with CREDIT_LOCK:
                d = credit_read()
                d["wanted"] = True
                credit_write(d)
            status, out = credit_call("/checkout", {"amount_usd": amount, "return_url": back})
            if status != 200 or not str(out.get("url") or "").startswith("https://"):
                self.send_json({"error": out.get("error") or "Could not open the payment page"}, code=502)
                return True
            self.send_json({"ok": True, "url": out["url"], "charge_usd": out.get("charge_usd")})
            return True

        if path == "/api/usage" and self.command == "GET":
            self.send_json(usage_log())
            return True

        if path == "/api/local/chat/history" and self.command == "GET":
            self.send_json({"messages": read_chat_log(LOCAL_CHAT_LOG),
                            "model": active_local_model()})
            return True

        if path == "/api/local/chat/fresh" and self.command == "POST":
            write_chat_log([], LOCAL_CHAT_LOG)
            self.send_json({"ok": True})
            return True

        if path == "/api/local/chat" and self.command == "POST":
            if not rate_allow(f"chat:{self.client_ip()}", CHAT_MAX, CHAT_WINDOW):
                self.send_json({"error": "Rate limit — slow down"}, code=429)
                return True
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            message = (body.get("message") or "").strip()
            if not message:
                self.send_json({"error": "message required"}, code=400)
                return True
            if len(message) > MAX_CHAT_LEN:
                self.send_json({"error": f"message too long (max {MAX_CHAT_LEN})"}, code=400)
                return True
            cfg = read_json_file(CONFIG)
            history = read_chat_log(LOCAL_CHAT_LOG)[-LOCAL_HISTORY_TURNS * 2:]
            reply = local_model_chat(message, history, cfg)
            if not reply:
                # Still downloading, failed, or not answering: say which.
                self.send_json({**no_brain_reply(), "source": "none"})
                return True
            now = int(time.time())
            with _chat_log_lock:
                write_chat_log(read_chat_log(LOCAL_CHAT_LOG) + [
                    {"role": "user", "text": message, "at": now},
                    {"role": "agent", "text": reply, "at": now},
                ], LOCAL_CHAT_LOG)
            self.send_json({"reply": reply, "source": "local"})
            return True

        if path == "/api/agent/chat/job" and self.command == "GET":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            self.send_json(chat_job_view((q.get("id") or [""])[0]))
            return True

        if path == "/api/agent/chat/pending" and self.command == "GET":
            self.send_json(chat_job_pending())
            return True

        if path == "/api/agent/chat/history" and self.command == "GET":
            self.send_json({"messages": read_chat_log()})
            return True

        if path == "/api/agent/chat/fresh" and self.command == "POST":
            # A fresh chat is fresh for the agent too: new thread, so it does
            # not keep answering from the conversation that was just cleared.
            cfg = read_json_file(CONFIG)
            cfg["dashboard_session"] = f"{DASHBOARD_SESSION}-{int(time.time())}"
            write_json_file(CONFIG, cfg)
            write_chat_log([])
            self.send_json({"ok": True})
            return True

        if path == "/api/agent/chat" and self.command == "POST":
            ip = self.client_ip()
            if not rate_allow(f"chat:{ip}", CHAT_MAX, CHAT_WINDOW):
                self.send_json({"error": "Rate limit — slow down"}, code=429)
                return True
            try:
                body = self.read_body_json()
            except (ValueError, json.JSONDecodeError):
                self.send_json({"error": "Invalid JSON"}, code=400)
                return True
            message = (body.get("message") or "").strip()
            if not message:
                self.send_json({"error": "message required"}, code=400)
                return True
            if len(message) > MAX_CHAT_LEN:
                self.send_json({"error": f"message too long (max {MAX_CHAT_LEN})"}, code=400)
                return True
            # No cloud key means the agent has nothing to talk to, so go
            # straight to the on-device model rather than waiting out a
            # timeout that was never going to produce an answer.
            cfg = read_json_file(CONFIG)
            # Stay on-device when asked to, or when there is no key to use.
            # A preference for local is not a promise the local model exists,
            # so a missing one still falls through to the cloud rather than
            # leaving the agent mute.
            history = body.get("history")
            if not isinstance(history, list):
                history = []
            # The caller's conversation identity. The agent keeps the actual
            # transcript under this key; the local model still gets the
            # explicit history above. Defaults to the dashboard session so a
            # plain chat POST from the web box is still one conversation.
            session_key = ((body.get("session") or "").strip()
                           or cfg.get("dashboard_session") or DASHBOARD_SESSION)
            # Only the dashboard's own chat box asks for this; the WhatsApp
            # bridge and the scripted greeting do not.
            record = bool(body.get("record"))

            def reply_json(payload):
                if record and payload.get("reply"):
                    append_chat_log(message, payload["reply"])
                self.send_json(payload)

            if cfg.get("prefer_local") or not agent_brain(cfg):
                reply = local_model_chat(message, history, cfg)
                if reply:
                    # Asked for something only the cloud agent can do (an
                    # app, the web, a reminder): the page adds a quiet line
                    # under the reply pointing to a cloud model, whatever the
                    # small model itself managed to say about it.
                    reply_json({"reply": reply, "source": "local",
                                "needs_cloud": bool(not agent_brain(cfg) and NEEDS_CLOUD.search(message))})
                    return True
                if agent_brain(cfg):
                    try:
                        reply = agent_chat(message, session_key)
                    except AgentProvisioningError as exc:
                        self.send_json({"reply": str(exc), "source": "provisioning"})
                        return True
                    reply_json({"reply": reply, "source": "cloud",
                                "note": "on-device model unavailable"})
                    return True
                # Not written into the transcript: it is a status, not
                # something the agent said.
                self.send_json({**no_brain_reply(), "source": "none"})
                return True
            if body.get("poll"):
                self.send_json({"job": chat_job_start(message, history, cfg, session_key)["id"]})
                return True
            try:
                reply = agent_chat(message, session_key)
                reply_json({"reply": reply, "source": "cloud"})
            except AgentProvisioningError as exc:
                # Not installed (yet): the on-device model answers if there is
                # one; otherwise a setting-up note, not a reply, so it is not
                # written into the transcript as if the agent had said it.
                local = local_model_chat(message, history, cfg)
                if local:
                    reply_json({"reply": local, "source": "local", "note": str(exc)})
                else:
                    self.send_json({"reply": str(exc), "source": "provisioning"})
            except SpendGuardError as exc:
                # Breaker tripped: the turn was never sent, so tell the user
                # plainly instead of surfacing it as an error.
                reply_json({"reply": str(exc), "source": "guard"})
            except subprocess.TimeoutExpired:
                self.send_json({"error": "Agent timed out"}, code=504)
            except Exception as exc:
                self.send_json({"error": str(exc)}, code=500)
            return True

        # Billing proxies — keep device_secret on device. Only reachable when
        # BILLING_ENABLED; with it off the whole surface is hidden and 404s.
        if BILLING_ENABLED and path == "/api/billing/balance" and self.command == "GET":
            code, data = cloud_request("GET", "/v1/wallet/balance")
            if code == 200 and isinstance(data, dict):
                cfg = read_json_file(CONFIG)
                if "balance_usd" in data:
                    cfg["balance_usd"] = data.get("balance_usd")
                if data.get("subscription_status"):
                    cfg["subscription_status"] = data.get("subscription_status")
                write_json_file(CONFIG, cfg)
            self.send_json(data, code=code)
            return True

        if BILLING_ENABLED and path == "/api/billing/confirm" and self.command == "POST":
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length) if length else b"{}"
            try:
                body = json.loads(raw.decode("utf-8") or "{}")
            except json.JSONDecodeError:
                body = {}
            if not isinstance(body, dict):
                body = {}
            code, data = cloud_request("POST", "/v1/payments/confirm", body)
            if code == 200 and isinstance(data, dict):
                cfg = read_json_file(CONFIG)
                if "balance_usd" in data:
                    cfg["balance_usd"] = data.get("balance_usd")
                if data.get("subscription_status"):
                    cfg["subscription_status"] = data.get("subscription_status")
                write_json_file(CONFIG, cfg)
            self.send_json(data, code=code)
            return True

        if BILLING_ENABLED and path == "/api/billing/checkout" and self.command == "POST":
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length) if length else b"{}"
            try:
                body = json.loads(raw.decode("utf-8") or "{}")
            except json.JSONDecodeError:
                body = {}
            if not isinstance(body, dict):
                body = {}
            # Prefer the URL the user is actually on (LAN IP, .local, or tunnel)
            if not body.get("return_url"):
                host = self.headers.get("Host") or "raspberrypi.local"
                proto = "https" if self.headers.get("X-Forwarded-Proto") == "https" else "http"
                body["return_url"] = f"{proto}://{host}/billing.html?paid=1"
            if not body.get("cancel_url"):
                host = self.headers.get("Host") or "raspberrypi.local"
                proto = "https" if self.headers.get("X-Forwarded-Proto") == "https" else "http"
                body["cancel_url"] = f"{proto}://{host}/billing.html"
            code, data = cloud_request("POST", "/v1/payments/checkout", body)
            self.send_json(data, code=code)
            return True

        self.send_json({"error": "Not found"}, code=404)
        return True

    def serve_static(self, path: str):
        # The owner's own layer, served from owner data (never overwritten).
        if path in ("/theme.css", "/overlay.js"):
            src = "/opt/sudo" + path
            if not os.path.isfile(src):
                self.send_error(404)
                return
            with open(src, "rb") as f:
                data = f.read()
            ctype = "text/css" if path.endswith(".css") else "application/javascript; charset=utf-8"
            self.send_bytes(data, content_type=ctype)
            return

        # Public like the page itself: a phone fetches these when it adds
        # sudo to the home screen, without the dashboard's session.
        if path == "/app-icon.png":
            src = APP_ICON if os.path.isfile(APP_ICON) else os.path.join(ROOT, "app-icon-default.png")
            try:
                with open(src, "rb") as f:
                    data = f.read()
            except OSError:
                self.send_error(404)
                return
            self.send_bytes(data, content_type="image/png")
            return

        if path == "/manifest.json":
            manifest = read_json_file(os.path.join(ROOT, "manifest.json"))
            v = app_icon_state()["version"]
            manifest["icons"] = [{"src": f"/app-icon.png?v={v}", "sizes": "512x512",
                                  "type": "image/png", "purpose": "any"}]
            self.send_bytes(json.dumps(manifest), content_type="application/manifest+json")
            return

        if path in ("/", ""):
            status = setup_status()
            if not status["profile_done"]:
                self.redirect("/onboarding.html")
                return
            path = "/index.html"

        # One responsive app shell owns each dashboard feature. Keeping these
        # URLs working also preserves old bookmarks and payment return URLs.
        if path in (
            "/dashboard.html",
            "/chat.html",
            "/connectors.html",
            "/channels.html",
            "/setup.html",
            "/billing.html",
            "/onboarding.html",
            "/login.html",
            "/contacts.html",
            "/house.html",
            "/screentime.html",
            "/hub.html",
            "/community.html",
        ):
            path = "/index.html"

        rel = path.lstrip("/")
        if not is_safe_relpath(rel):
            self.send_error(400)
            return

        file_path = os.path.realpath(os.path.join(ROOT, rel))
        root_real = os.path.realpath(ROOT)
        if not file_path.startswith(root_real + os.sep) and file_path != root_real:
            self.send_error(403)
            return
        if not os.path.isfile(file_path):
            self.send_error(404)
            return

        with open(file_path, "rb") as f:
            data = f.read()

        # Never inject secrets into HTML beyond api base for legacy; billing uses proxy now
        if file_path.endswith("billing.html"):
            # Keep placeholder empty — billing uses same-origin /api/billing/*
            inject = b'<script>window.SUDO_USE_PROXY=true;</script>'
            data = data.replace(b"</head>", inject + b"</head>", 1)

        # The owner's own layer. theme.css and overlay.js live in /opt/sudo
        # (owner data, never overwritten by an update) and are pulled into the
        # page only if they exist. This is the public seam: the look, and a
        # place to add things, promised to survive releases. Our own markup and
        # class names stay private and may change.
        if file_path.endswith("index.html"):
            # iPhones ignore the manifest's icon and read this link instead,
            # once, when "Add to Home Screen" is tapped. The version makes a
            # new icon a new URL, so the phone never reuses the old picture.
            v = app_icon_state()["version"]
            icon = f'<link rel="apple-touch-icon" href="/app-icon.png?v={v}">'.encode()
            data = data.replace(b"</head>", icon + b"</head>", 1)
            # Which version this page is. After an update the page compares
            # it with the device's and reloads itself; it used to keep showing
            # the old page under a "1.0.60" version line.
            ver = re.sub(r"[^0-9A-Za-z.\-]", "", read_text(VERSION_FILE) or "")[:32]
            data = data.replace(b"</head>", f'<meta name="sudo-version" content="{ver}">'.encode() + b"</head>", 1)
            if os.path.isfile("/opt/sudo/theme.css"):
                link = b'<link rel="stylesheet" href="/theme.css">'
                data = data.replace(b"</head>", link + b"</head>", 1)
            if os.path.isfile("/opt/sudo/overlay.js"):
                script = b'<script src="/overlay.js"></script>'
                data = data.replace(b"</body>", script + b"</body>", 1)

        content_type = "text/html; charset=utf-8"
        if file_path.endswith(".js"):
            # i18n.js is UTF-8 (Chinese, Arabic); say so rather than leave the
            # browser to guess from the page.
            content_type = "application/javascript; charset=utf-8"
        elif file_path.endswith(".css"):
            content_type = "text/css"
        elif file_path.endswith(".json"):
            content_type = "application/json"
        elif file_path.endswith(".svg"):
            content_type = "image/svg+xml"

        self.send_bytes(data, content_type=content_type)

    def do_OPTIONS(self):
        self.send_response(204)
        self.security_headers()
        self.end_headers()

    def proxy_owner_app(self, path):
        """/apps/<slug>/... -> the app's own service on 127.0.0.1 (see
        sudo-app.sh). Same door as the dashboard: open at home, the
        dashboard password over the public link."""
        parts = path.split("/", 3)          # ["", "apps", slug, rest]
        slug = parts[2] if len(parts) > 2 else ""
        app = owner_app(slug)
        if not app:
            self.send_error(404)
            return
        if len(parts) < 4:                  # /apps/<slug> -> /apps/<slug>/
            self.send_response(301)
            self.send_header("Location", f"/apps/{slug}/")
            self.end_headers()
            return
        if self.via_tunnel() and remote_password_required() and not self.session_ok():
            self.send_response(302)
            self.send_header("Location", "/?next=" + urllib.parse.quote(f"/apps/{slug}/"))
            self.end_headers()
            return
        query = urllib.parse.urlparse(self.path).query
        target = f"http://127.0.0.1:{app['port']}/{parts[3]}" + (f"?{query}" if query else "")
        length = int(self.headers.get("Content-Length") or 0)
        if length > OWNER_APP_MAX_BODY:
            self.send_error(413)
            return
        body = self.rfile.read(length) if length else None
        skip = {"host", "connection", "content-length", "cookie", "authorization",
                "accept-encoding", "transfer-encoding"}
        headers = {k: v for k, v in self.headers.items() if k.lower() not in skip}
        # The dashboard's own session cookie stays with the dashboard.
        cookies = [c for c in (self.headers.get("Cookie") or "").split(";")
                   if c.strip() and not c.strip().startswith(COOKIE_NAME + "=")]
        if cookies:
            headers["Cookie"] = ";".join(cookies)
        headers["X-Forwarded-Prefix"] = f"/apps/{slug}"
        req = urllib.request.Request(target, data=body, headers=headers, method=self.command)

        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *a, **k):
                return None
        try:
            resp = urllib.request.build_opener(NoRedirect).open(req, timeout=60)
        except urllib.error.HTTPError as err:
            resp = err
        except Exception:  # noqa: BLE001 - the app is down or starting
            self.send_bytes(OWNER_APP_DOWN.format(name=html.escape(app.get("name") or slug)).encode(),
                            code=502)
            return
        data = resp.read(OWNER_APP_MAX_BODY + 1)[:OWNER_APP_MAX_BODY]
        self.send_response(resp.status if hasattr(resp, "status") else resp.code)
        for k, v in resp.headers.items():
            low = k.lower()
            if low in ("connection", "transfer-encoding", "content-length", "server", "date"):
                continue
            if low == "location" and v.startswith("/") and not v.startswith(f"/apps/{slug}/"):
                v = f"/apps/{slug}" + v
            if low == "set-cookie":
                v = re.sub(r"(?i)path=/(?=;|$)", f"Path=/apps/{slug}/", v)
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def route_owner_app(self, path) -> bool:
        if path == "/apps" or path.startswith("/apps/"):
            self.proxy_owner_app(path)
            return True
        return False

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path.startswith("/api/"):
            self.handle_api(path)
            return
        if self.route_owner_app(path):
            return
        self.serve_static(path)

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        if path.startswith("/api/"):
            self.handle_api(path)
            return
        if self.route_owner_app(path):
            return
        self.send_error(405)

    # Only the open-loops endpoint takes these; anything else falls through
    # handle_api to its usual not-found. Owner apps take every method.
    do_PATCH = do_POST
    do_DELETE = do_POST
    do_PUT = do_POST


def migrate_config_if_needed() -> None:
    """Carry the owner's config across versions before anything reads it.
    An update never overwrites config.json, but a release that renames or
    reshapes a setting would leave the old key ignored -- the choice still
    there, just no longer doing anything. This closes that gap. Safe to call
    every start: it is a no-op once the file is current."""
    candidates = [
        "/usr/local/bin/sudo-migrate-config.py",
        os.path.join(os.path.dirname(ROOT), "sudo-pi", "migrate-config.py"),
    ]
    for path in candidates:
        if not os.path.isfile(path):
            continue
        try:
            spec = importlib.util.spec_from_file_location("sudo_migrate_config", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.migrate(CONFIG)
        except Exception as exc:  # noqa: BLE001 - never block startup on this
            print(f"config migration skipped: {exc}", flush=True)
        return


if __name__ == "__main__":
    # Carry the owner's saved choices forward before anything reads them.
    migrate_config_if_needed()
    # Ensure secrets exist (offline-safe)
    if os.path.isfile("/usr/local/bin/sudo-device-secrets.sh"):
        subprocess.run(["/usr/local/bin/sudo-device-secrets.sh"], check=False)

    finish_first_update()

    if home_scan is not None:
        home_scan.start(notify=notify_owner, after_scan=home_after_scan)

    os.chdir(ROOT)

    class ReuseHTTPServer(http.server.ThreadingHTTPServer):
        allow_reuse_address = True
        daemon_threads = True

    try:
        server = ReuseHTTPServer((BIND, PORT), DashboardHandler)
    except AttributeError:
        import socketserver

        class Fallback(socketserver.ThreadingMixIn, http.server.HTTPServer):
            allow_reuse_address = True
            daemon_threads = True

        server = Fallback((BIND, PORT), DashboardHandler)

    default_remote_on()
    threading.Thread(target=telegram_local_loop, name="telegram-local", daemon=True).start()
    threading.Thread(target=channel_watch_loop, name="channel-watch", daemon=True).start()
    threading.Thread(target=credit_notify_loop, name="credit-watch", daemon=True).start()
    threading.Thread(target=credit_auto_start_loop, name="credit-auto-start", daemon=True).start()

    print(f"Sudo Dashboard listening on {BIND}:{PORT} remote={remote_enabled()}")
    server.serve_forever()
