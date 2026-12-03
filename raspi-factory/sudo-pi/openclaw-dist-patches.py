#!/usr/bin/env python3
"""
Two fixes to OpenClaw 2026.6.11's own code (dist/), applied on every gateway start.

Why: an owner sent a 97,000-word book over WhatsApp. Once the agent had read
part of it, every tool result after that came back blank -- even its own notes
-- so it told him "my file tools are returning blank pages" and could not do
the job. Two bugs in 2026.6.11, both fixed upstream in 2026.10.8 and both
already proven on Claudia (Oct 2026):

1. protect-current-turn-results: all tool results in a conversation share a
   256,000-character budget. Older results are frozen (prompt cache), so once
   history passes the budget, only the NEWEST results can be cut -- and they
   are cut to "". Fix: never cut results from the current turn.
2. empty-result-placeholder: the openai-completions adapter (OpenRouter,
   DeepSeek, Kimi...) turned any empty result into "(see attached image)",
   which the agent then misread. Fix: say "(tool returned no output)".

Each patch is found by its text, not file name (names carry build hashes). A
patch already in place is left alone; one whose text is gone (OpenClaw
changed) is reported and skipped. Never exits non-zero, so it can never stop
the gateway from starting. Log: /var/log/sudo-openclaw-dist-patches.log

Usage: sudo-openclaw-dist-patches.py [--check]
"""
import glob, json, os, shutil, subprocess, sys, time

DIST = os.environ.get("OPENCLAW_DIST") or "/opt/openclaw/node_modules/openclaw/dist"
LOG = os.environ.get("SUDO_DIST_PATCH_LOG") or "/var/log/sudo-openclaw-dist-patches.log"

PATCHES = [
    {
        "name": "protect-current-turn-results",
        "glob": "tool-result-truncation-*.js",
        "marker": "SUDO PATCH: never reduce tool results from the current turn",
        "old": (
            "\t\taggregateEligible: item.entry.aggregateEligible !== false\n"
            "\t})).filter((item) => item.textLength > 0);\n"
            "\tif (candidates.length < 2) return [];"
        ),
        "new": (
            "\t\taggregateEligible: item.entry.aggregateEligible !== false\n"
            "\t})).filter((item) => item.textLength > 0);\n"
            "\t// SUDO PATCH: never reduce tool results from the current turn (after the last user\n"
            "\t// message). Older results are frozen for prompt-cache stability, so once history\n"
            "\t// passes the aggregate budget the newest results were the only ones left to cut,\n"
            "\t// and they were cut to \"\" -- the agent saw every fresh result as blank.\n"
            "\tlet lastUserIndex = -1;\n"
            "\tparams.branch.forEach((entry, index) => { if (entry.type === \"message\" && entry.message && entry.message.role === \"user\") lastUserIndex = index; });\n"
            "\tfor (const item of candidates) if (item.index > lastUserIndex) item.aggregateEligible = false;\n"
            "\tif (candidates.length < 2) return [];"
        ),
    },
    {
        "name": "empty-result-placeholder",
        "glob": "openai-completions-*.js",
        "marker": '(hasImages ? "(see attached image)" : "(tool returned no output)")',
        "old": 'content: sanitizeSurrogates(textResult.length > 0 ? textResult : "(see attached image)"),',
        "new": 'content: sanitizeSurrogates(textResult.length > 0 ? textResult : (hasImages ? "(see attached image)" : "(tool returned no output)")),',
    },
]


def version():
    try:
        with open(os.path.join(DIST, "..", "package.json"), encoding="utf-8") as f:
            return json.load(f).get("version", "?")
    except Exception:
        return "?"


def apply_one(p, check_only):
    texts = {}
    for fp in sorted(glob.glob(os.path.join(DIST, p["glob"]))):
        try:
            with open(fp, encoding="utf-8") as f:
                texts[fp] = f.read()
        except OSError:
            pass
    if any(p["marker"] in t for t in texts.values()):
        return "ok"
    targets = [fp for fp, t in texts.items() if t.count(p["old"]) == 1]
    if not targets:
        return "not-found"          # OpenClaw changed: this fix needs looking at again
    if check_only:
        return "missing"
    for fp in targets:
        bak = fp + ".sudo-orig"
        if not os.path.exists(bak):
            shutil.copy2(fp, bak)
        # Ends in .js so node --check reads it as the same kind of module.
        tmp = fp[:-3] + ".sudo-tmp.js"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(texts[fp].replace(p["old"], p["new"], 1))
        shutil.copymode(fp, tmp)
        chk = subprocess.run(["node", "--check", tmp], capture_output=True, text=True)
        if chk.returncode != 0:
            os.remove(tmp)
            return "failed: " + chk.stderr.strip()[-200:]
        os.replace(tmp, fp)
    return "applied"


def main():
    check_only = "--check" in sys.argv
    results = {}
    for p in PATCHES:
        try:
            results[p["name"]] = apply_one(p, check_only)
        except Exception as exc:  # noqa: BLE001 - reported, never fatal
            results[p["name"]] = f"error: {exc}"
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "openclaw": version(),
           "check": check_only, "results": results}
    print(json.dumps(rec))
    if not check_only:
        try:
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
        except OSError:
            pass


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        print(f"dist-patches: {exc}", file=sys.stderr)
    sys.exit(0)
