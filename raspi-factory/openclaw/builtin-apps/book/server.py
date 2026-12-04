#!/usr/bin/env python3
"""Book: edit and polish a whole book with the owner's agent, every version kept.

Built into every Sudo (sudo-app.sh builtin). Runs as the unprivileged user
"sudoapps" on 127.0.0.1:$PORT; the dashboard serves it at /apps/book/ behind
its own lock. Standard library only.

Everything is kept as plain files under $APP_DATA so the owner's agent can
read the book too:

  books/<book>/book.json                      title, chapter order, removed chapters
  books/<book>/chapters/<ch>/meta.json        chapter title and its versions
  books/<book>/chapters/<ch>/v0001.txt ...    the text of each version
  books/<book>/chapters/<ch>/suggestion.json  the agent's polish, waiting for review
  books/<book>/checkpoints.json               the whole book at moments worth going back to
  books/<book>/polish.json                    the polishing run, if one is going
  books/<book>/notes.json                     notes the agent wrote earlier, as points

Polishing goes chapter by chapter through the dashboard (/api/apps/polish,
which hands each passage to the owner's agent). What comes back is only a
suggestion: the book changes when the owner keeps it.

Nothing is ever deleted. Writing is saved as you type into the current
version; a new version starts with each writing session (a pause of 20
minutes or more), after a restore, an import or a change by the agent, and
whenever the owner names a version.
"""
import datetime
import difflib
import html
import io
import json
import os
import re
import secrets
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from xml.etree import ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "static")
DATA = os.environ.get("APP_DATA") or os.path.join(HERE, "data")
BOOKS = os.path.join(DATA, "books")
SESSION_GAP = 20 * 60          # a pause this long starts a new version
DASHBOARD = os.environ.get("SUDO_DASHBOARD", "http://127.0.0.1")
CHUNK_WORDS = 1500             # one passage per agent turn; long replies drift
POLISH_HOW = ("light", "smooth", "custom", "notes")
MAX_UPLOAD = 24 * 1024 * 1024
LOCK = threading.RLock()

ID_RE = re.compile(r"^[a-z0-9]{6,16}$")
WORD_RE = re.compile(r"[぀-ヿ㐀-鿿豈-﫿]|[^\s぀-ヿ㐀-鿿豈-﫿]+")


class Bad(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


# ── Files ────────────────────────────────────────────────────────────────────

def now() -> int:
    return int(time.time())


def new_id() -> str:
    return secrets.token_hex(4)


def words(text: str) -> int:
    return len(WORD_RE.findall(text or ""))


def write_atomic(path: str, data: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp-{os.getpid()}-{threading.get_ident()}"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def read_json(path: str, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def write_json(path: str, obj) -> None:
    write_atomic(path, json.dumps(obj, ensure_ascii=False, indent=1))


def read_text(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return ""


def clean_title(value, fallback="") -> str:
    value = re.sub(r"\s+", " ", str(value or "")).strip()
    return value[:200] or fallback


def norm_text(text: str) -> str:
    text = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    return text[:5_000_000]


def book_dir(bid: str) -> str:
    if not ID_RE.match(bid or ""):
        raise Bad(404, "no such book")
    return os.path.join(BOOKS, bid)


def chapter_dir(bid: str, cid: str) -> str:
    if not ID_RE.match(cid or ""):
        raise Bad(404, "no such chapter")
    return os.path.join(book_dir(bid), "chapters", cid)


def load_book(bid: str) -> dict:
    book = read_json(os.path.join(book_dir(bid), "book.json"))
    if not book:
        raise Bad(404, "no such book")
    book.setdefault("chapters", [])
    book.setdefault("removed", [])
    return book


def save_book(book: dict) -> None:
    book["updated"] = now()
    write_json(os.path.join(book_dir(book["id"]), "book.json"), book)


def load_chapter(bid: str, cid: str) -> dict:
    meta = read_json(os.path.join(chapter_dir(bid, cid), "meta.json"))
    if not meta:
        raise Bad(404, "no such chapter")
    meta.setdefault("versions", [])
    return meta


def save_chapter(bid: str, meta: dict) -> None:
    write_json(os.path.join(chapter_dir(bid, meta["id"]), "meta.json"), meta)


def version_path(bid: str, cid: str, n: int) -> str:
    return os.path.join(chapter_dir(bid, cid), f"v{int(n):04d}.txt")


def version_text(bid: str, cid: str, n: int) -> str:
    return read_text(version_path(bid, cid, n))


def latest(meta: dict):
    return meta["versions"][-1] if meta["versions"] else None


def find_version(meta: dict, n) -> dict:
    try:
        n = int(n)
    except (TypeError, ValueError):
        raise Bad(404, "no such version")
    for v in meta["versions"]:
        if v["n"] == n:
            return v
    raise Bad(404, "no such version")


def add_version(bid: str, meta: dict, text: str, source: str, **extra) -> dict:
    n = (latest(meta) or {"n": 0})["n"] + 1
    write_atomic(version_path(bid, meta["id"], n), text)
    v = {"n": n, "created": now(), "updated": now(), "words": words(text), "source": source}
    v.update({k: val for k, val in extra.items() if val not in (None, "")})
    meta["versions"].append(v)
    meta["updated"] = v["updated"]
    save_chapter(bid, meta)
    return v


def chapter_summary(bid: str, cid: str) -> dict:
    meta = load_chapter(bid, cid)
    last = latest(meta) or {}
    return {"id": cid, "title": meta.get("title", ""), "words": last.get("words", 0),
            "updated": last.get("updated") or meta.get("created", 0),
            "versions": len(meta["versions"])}


def book_summary(book: dict) -> dict:
    chapters = []
    for cid in book["chapters"]:
        try:
            chapters.append(chapter_summary(book["id"], cid))
        except Bad:
            continue
    return {"id": book["id"], "title": book.get("title", ""), "created": book.get("created", 0),
            "updated": max([c["updated"] for c in chapters] + [book.get("updated", 0)]),
            "words": sum(c["words"] for c in chapters), "chapters": chapters}


def removed_summary(book: dict) -> list:
    out = []
    for cid in book["removed"]:
        try:
            out.append(chapter_summary(book["id"], cid))
        except Bad:
            continue
    return out


def list_books() -> list:
    out = []
    try:
        names = os.listdir(BOOKS)
    except OSError:
        return out
    for bid in names:
        if not ID_RE.match(bid):
            continue
        try:
            s = book_summary(load_book(bid))
        except Bad:
            continue
        out.append({"id": s["id"], "title": s["title"], "words": s["words"],
                    "chapters": len(s["chapters"]), "updated": s["updated"]})
    return sorted(out, key=lambda b: -b["updated"])


def create_book(title: str) -> dict:
    bid = new_id()
    book = {"id": bid, "title": clean_title(title, "Untitled"), "created": now(),
            "chapters": [], "removed": []}
    os.makedirs(os.path.join(book_dir(bid), "chapters"), exist_ok=True)
    save_book(book)
    return book


def create_chapter(book: dict, title: str, text: str = "", source: str = "new", **extra) -> dict:
    cid = new_id()
    meta = {"id": cid, "title": clean_title(title, "Untitled"), "created": now(), "versions": []}
    os.makedirs(chapter_dir(book["id"], cid), exist_ok=True)
    add_version(book["id"], meta, norm_text(text), source, **extra)
    book["chapters"].append(cid)
    save_book(book)
    return meta


def save_writing(bid: str, cid: str, text: str, base, title=None) -> dict:
    """The editor's autosave. Writes into the current version while the same
    writing session goes on; anything else starts a new version, so nothing
    is ever overwritten that the owner might want back."""
    meta = load_chapter(bid, cid)
    if title is not None:
        t = clean_title(title)
        if t and t != meta.get("title"):
            meta["title"] = t
            save_chapter(bid, meta)
    text = norm_text(text)
    last = latest(meta)
    if last and version_text(bid, cid, last["n"]) == text:
        return {"version": last, "same": True}
    same_session = (
        last is not None
        and last.get("source") in ("edit", "new")
        and not last.get("label")
        and str(base) == str(last["n"])
        and now() - last["updated"] < SESSION_GAP
    )
    if same_session:
        write_atomic(version_path(bid, cid, last["n"]), text)
        last["updated"] = now()
        last["words"] = words(text)
        last["source"] = "edit"
        meta["updated"] = last["updated"]
        save_chapter(bid, meta)
        return {"version": last}
    return {"version": add_version(bid, meta, text, "edit")}


# ── The whole book at a moment (checkpoints) ─────────────────────────────────

def checkpoints_path(bid: str) -> str:
    return os.path.join(book_dir(bid), "checkpoints.json")


def load_checkpoints(bid: str) -> list:
    return read_json(checkpoints_path(bid), []) or []


def checkpoint(bid: str, kind: str, label: str = "") -> dict:
    """Remember which version every chapter is at, so the whole book can be
    compared with or taken back to this moment."""
    book = load_book(bid)
    vmap = {}
    for cid in book["chapters"]:
        try:
            last = latest(load_chapter(bid, cid))
        except Bad:
            continue
        if last:
            vmap[cid] = last["n"]
    cps = load_checkpoints(bid)
    cp = {"id": new_id(), "created": now(), "kind": kind, "label": clean_title(label)[:80],
          "chapters": list(book["chapters"]), "map": vmap,
          "words": sum(version_words(bid, c, n) for c, n in vmap.items())}
    cps.append(cp)
    write_json(checkpoints_path(bid), cps)
    return cp


def version_words(bid, cid, n) -> int:
    try:
        return find_version(load_chapter(bid, cid), n).get("words", 0)
    except Bad:
        return 0


def checkpoint_changes(bid: str, cp: dict) -> list:
    """Chapters that differ between the checkpoint and now."""
    book = load_book(bid)
    out = []
    for cid in book["chapters"]:
        try:
            meta = load_chapter(bid, cid)
        except Bad:
            continue
        last = latest(meta)
        then = cp["map"].get(cid)
        if then and last and then == last["n"]:
            continue
        old = version_text(bid, cid, then) if then else ""
        new = version_text(bid, cid, last["n"]) if last else ""
        if old == new:
            continue
        d = diff(old, new)
        out.append({"id": cid, "title": meta.get("title", ""), "then": then, "now": last["n"] if last else 0,
                    "added": d["added"], "removed": d["removed"]})
    return out


def restore_checkpoint(bid: str, cp: dict) -> int:
    checkpoint(bid, "before-restore")
    book = load_book(bid)
    changed = 0
    for cid, n in cp["map"].items():
        if cid not in book["chapters"]:
            continue
        meta = load_chapter(bid, cid)
        text = version_text(bid, cid, n)
        last = latest(meta)
        if last and version_text(bid, cid, last["n"]) == text:
            continue
        add_version(bid, meta, text, "restore", restored_from=n)
        changed += 1
    return changed


# ── The agent's polish: suggestions waiting for review ───────────────────────

def suggestion_path(bid: str, cid: str) -> str:
    return os.path.join(chapter_dir(bid, cid), "suggestion.json")


def load_suggestion(bid: str, cid: str):
    return read_json(suggestion_path(bid, cid))


def settle_suggestion(bid: str, cid: str, outcome: str) -> None:
    """Out of the review list, but kept on disk: nothing is ever deleted."""
    path = suggestion_path(bid, cid)
    sug = read_json(path)
    if not sug:
        return
    sug["outcome"], sug["settled"] = outcome, now()
    write_json(os.path.join(chapter_dir(bid, cid), f"suggestion-{now()}-{outcome}.json"), sug)
    os.remove(path)


def keep_suggestion(bid: str, cid: str):
    sug = load_suggestion(bid, cid)
    if not sug:
        raise Bad(404, "no suggestion")
    meta = load_chapter(bid, cid)
    v = add_version(bid, meta, norm_text(sug["text"]), "agent", polish=sug.get("how"))
    settle_suggestion(bid, cid, "kept")
    return v


def suggestions(bid: str) -> list:
    book = load_book(bid)
    out = []
    for i, cid in enumerate(book["chapters"]):
        sug = load_suggestion(bid, cid)
        if not sug:
            continue
        meta = load_chapter(bid, cid)
        last = latest(meta)
        d = diff(version_text(bid, cid, last["n"]) if last else "", sug["text"])
        out.append({"id": cid, "title": meta.get("title", ""), "position": i + 1,
                    "added": d["added"], "removed": d["removed"], "how": sug.get("how"),
                    "created": sug.get("created"), "edited_since": bool(last and last["n"] != sug.get("base"))})
    return out


# ── Polishing run ────────────────────────────────────────────────────────────

RUNNERS: dict = {}


def polish_path(bid: str) -> str:
    return os.path.join(book_dir(bid), "polish.json")


def chunks(text: str) -> list:
    """Passages of about CHUNK_WORDS words, cut at paragraph ends."""
    out, cur, n = [], [], 0
    for para in text.split("\n"):
        w = words(para)
        if cur and n + w > CHUNK_WORDS:
            out.append("\n".join(cur))
            cur, n = [], 0
        cur.append(para)
        n += w
    if cur:
        out.append("\n".join(cur))
    return out


def ask_agent(text: str, how: str, note: str, session: str = "") -> str:
    body = json.dumps({"text": text, "how": how, "note": note, "session": session}).encode()
    req = urllib.request.Request(DASHBOARD + "/api/apps/polish", data=body, method="POST",
                                 headers={"Content-Type": "application/json", "X-Sudo-App": "book"})
    try:
        with urllib.request.urlopen(req, timeout=960) as r:
            data = json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as err:
        try:
            data = json.loads(err.read().decode() or "{}")
        except ValueError:
            data = {}
        raise RuntimeError(data.get("error") or f"http {err.code}")
    except (urllib.error.URLError, OSError) as err:
        raise RuntimeError(f"agent unreachable: {err}")
    if not data.get("text"):
        raise RuntimeError(data.get("error") or "empty")
    return data["text"]


def run_polish(bid: str) -> None:
    while True:
        with LOCK:
            job = read_json(polish_path(bid))
            if not job or job.get("state") != "running":
                RUNNERS.pop(bid, None)
                return
            todo = [c for c in job["chapters"] if c not in job["done"] and c not in job["failed"]]
            if not todo:
                job["state"], job["finished"] = "done", now()
                job.pop("current", None)
                write_json(polish_path(bid), job)
                RUNNERS.pop(bid, None)
                return
            cid = todo[0]
            job["current"] = cid
            write_json(polish_path(bid), job)
            try:
                meta = load_chapter(bid, cid)
            except Bad:
                job["failed"][cid] = "missing"
                write_json(polish_path(bid), job)
                continue
            last = latest(meta)
            text = version_text(bid, cid, last["n"]) if last else ""
            base = last["n"] if last else 0
        reason = ""
        out = []
        for piece in chunks(text):
            if not piece.strip():
                out.append(piece)
                continue
            try:
                note = (job.get("notes") or {}).get(cid, "") if job["how"] == "notes" else job.get("note", "")
                got = norm_text(ask_agent(piece, job["how"], note,
                                          f"{job['id']}-{cid}")).strip("\n")
            except RuntimeError as err:
                reason = str(err)[:300]
                break
            lead = piece[:len(piece) - len(piece.lstrip("\n"))]
            out.append(lead + got)
        with LOCK:
            job = read_json(polish_path(bid)) or job
            if job.get("state") != "running":
                RUNNERS.pop(bid, None)
                return
            if reason:
                job["failed"][cid] = reason
                # Out of credit or no agent: the rest would fail the same way.
                if any(k in reason.lower() for k in ("credit", "no-agent", "not configured", "unreachable")):
                    job["state"], job["finished"] = "stopped", now()
                    job["stop_reason"] = reason
            else:
                new = "\n".join(out)
                if new.strip() != text.strip():
                    write_json(suggestion_path(bid, cid), {"text": new, "base": base, "how": job["how"],
                                                         "note": job.get("note", ""), "created": now(),
                                                         "job": job["id"]})
                job["done"].append(cid)
            job.pop("current", None)
            write_json(polish_path(bid), job)


def start_runner(bid: str) -> None:
    if bid in RUNNERS and RUNNERS[bid].is_alive():
        return
    t = threading.Thread(target=run_polish, args=(bid,), daemon=True)
    RUNNERS[bid] = t
    t.start()


def resume_runs() -> None:
    try:
        for bid in os.listdir(BOOKS):
            if ID_RE.match(bid) and (read_json(os.path.join(BOOKS, bid, "notes.json")) or {}).get("state") == "reading":
                threading.Thread(target=read_notes, args=(bid,), daemon=True).start()
    except OSError:
        pass
    try:
        names = os.listdir(BOOKS)
    except OSError:
        return
    for bid in names:
        if ID_RE.match(bid) and (read_json(os.path.join(BOOKS, bid, "polish.json")) or {}).get("state") == "running":
            start_runner(bid)


def polish_status(bid: str):
    job = read_json(polish_path(bid))
    if not job:
        return None
    out = {k: job.get(k) for k in ("id", "state", "how", "note", "started", "finished", "current", "stop_reason")}
    out.update(total=len(job["chapters"]), done=len(job["done"]), failed=len(job["failed"]))
    return out


# ── Notes the agent already wrote about the book ─────────────────────────────

def notes_path(bid: str) -> str:
    return os.path.join(book_dir(bid), "notes.json")


def ask_dashboard(path: str, body: dict, timeout: int = 960) -> dict:
    req = urllib.request.Request(DASHBOARD + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "X-Sudo-App": "book"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as err:
        try:
            data = json.loads(err.read().decode() or "{}")
        except ValueError:
            data = {}
        raise RuntimeError(data.get("error") or f"http {err.code}")
    except (urllib.error.URLError, OSError) as err:
        raise RuntimeError(f"agent unreachable: {err}")


def match_chapter(title: str, chapters: list):
    """The book's chapter a point names: exact, then without punctuation, then
    by its number or a title contained in the other."""
    if not title:
        return None
    k = key(title)
    for cid, t in chapters:
        if t == title or key(t) == k:
            return cid
    for cid, t in chapters:
        kt = key(t)
        if kt and k and (kt in k or k in kt):
            return cid
    m = re.search(r"\d+", title)
    if m:
        for cid, t in chapters:
            n = re.search(r"\d+", t)
            if n and n.group(0) == m.group(0):
                return cid
    return None


def read_notes(bid: str) -> None:
    """Has the agent turn its earlier notes into points (in the background)."""
    with LOCK:
        notes = read_json(notes_path(bid)) or {}
        book = load_book(bid)
        chapters = []
        for cid in book["chapters"]:
            try:
                chapters.append((cid, load_chapter(bid, cid).get("title", "")))
            except Bad:
                continue
    try:
        out = ask_dashboard("/api/apps/notes", {"report": notes.get("text", ""), "chapters": [t for _, t in chapters]})
        items = []
        for it in out.get("items") or []:
            it["chapter_id"] = match_chapter(it.get("chapter", ""), chapters)
            items.append(it)
        state, error = "ready", ""
    except RuntimeError as err:
        items, state, error = [], "failed", str(err)[:300]
    with LOCK:
        notes = read_json(notes_path(bid)) or notes
        notes.update(items=items, state=state, error=error, read=now())
        write_json(notes_path(bid), notes)


def notes_summary(bid: str):
    notes = read_json(notes_path(bid))
    if not notes:
        return None
    items = notes.get("items") or []
    return {"state": notes.get("state"), "error": notes.get("error", ""), "points": len(items),
            "chapters": len({i.get("chapter_id") for i in items if i.get("chapter_id")}),
            "name": notes.get("name", ""), "kind": notes.get("kind", ""), "when": notes.get("when", 0)}


def notes_for(notes: dict, cid: str) -> str:
    """The points for one chapter, plus those about the whole book."""
    lines = []
    for it in notes.get("items") or []:
        # Which version of a fact is true, or how the book is built, is the
        # author's call: those points are shown, never applied.
        if it.get("kind") in ("facts", "structure"):
            continue
        if it.get("chapter_id") in (cid, None):
            q = f' (about: "{it["quote"]}")' if it.get("quote") else ""
            lines.append(f"- {it['point']}{q}")
    return "\n".join(lines)[:7000]


# ── Books the owner already sent their agent ─────────────────────────────────

def imported_docs() -> list:
    return read_json(os.path.join(DATA, "imported-documents.json"), []) or []


def mark_imported(doc: str) -> None:
    if doc and re.fullmatch(r"[a-f0-9]{8,40}", doc):
        docs = imported_docs()
        if doc not in docs:
            docs.append(doc)
            write_json(os.path.join(DATA, "imported-documents.json"), docs)


# ── Comparing versions ───────────────────────────────────────────────────────

TOKEN_RE = re.compile(r"\s+|[぀-ヿ㐀-鿿豈-﫿]|[^\s぀-ヿ㐀-鿿豈-﫿]+")


def _word_diff(a: str, b: str, out: list) -> None:
    ta, tb = TOKEN_RE.findall(a), TOKEN_RE.findall(b)
    sm = difflib.SequenceMatcher(None, ta, tb, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            out.append(["=", "".join(ta[i1:i2])])
        else:
            if i2 > i1:
                out.append(["-", "".join(ta[i1:i2])])
            if j2 > j1:
                out.append(["+", "".join(tb[j1:j2])])


def diff(a: str, b: str) -> dict:
    """Paragraphs first, then words inside the paragraphs that changed, so a
    whole chapter compares quickly on a Pi."""
    pa, pb = a.split("\n"), b.split("\n")
    sm = difflib.SequenceMatcher(None, pa, pb, autojunk=False)
    out: list = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            out.append(["=", "\n".join(pa[i1:i2]) + "\n"])
        elif op == "delete":
            out.append(["-", "\n".join(pa[i1:i2]) + "\n"])
        elif op == "insert":
            out.append(["+", "\n".join(pb[j1:j2]) + "\n"])
        else:
            _word_diff("\n".join(pa[i1:i2]) + "\n", "\n".join(pb[j1:j2]) + "\n", out)
    merged: list = []
    for op, text in out:
        if merged and merged[-1][0] == op:
            merged[-1][1] += text
        else:
            merged.append([op, text])
    if merged and merged[-1][1].endswith("\n"):
        merged[-1][1] = merged[-1][1][:-1]
    return {"segments": merged,
            "added": sum(words(t) for op, t in merged if op == "+"),
            "removed": sum(words(t) for op, t in merged if op == "-")}


# ── Import and export ────────────────────────────────────────────────────────

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
CHAPTER_RE = re.compile(
    r"^\s*(chapter|chap\.|cap[ií]tulo|cap\.|part|parte|prologue|pr[oó]logo|epilogue|ep[ií]logo|"
    r"introduction|introducci[oó]n|الفصل|فصل|المقدمة|الخاتمة)\b[^\n]{0,80}$"
    r"|^\s*第[\d一二三四五六七八九十百千零〇两]+[章回节部][^\n]{0,40}$",
    re.IGNORECASE)


def docx_paragraphs(data: bytes) -> list:
    """[(style, text)] from a .docx, without any library."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        root = ET.fromstring(z.read("word/document.xml"))
    except (zipfile.BadZipFile, KeyError, ET.ParseError):
        raise Bad(400, "unreadable")
    styles = {}
    try:
        sroot = ET.fromstring(z.read("word/styles.xml"))
        for st in sroot.iter(W + "style"):
            sid = st.get(W + "styleId") or ""
            name = st.find(W + "name")
            styles[sid] = (name.get(W + "val") if name is not None else sid) or sid
    except (KeyError, ET.ParseError):
        pass
    out = []
    body = root.find(W + "body")
    if body is None:
        return out
    for p in body.iter(W + "p"):
        style = ""
        ppr = p.find(W + "pPr")
        if ppr is not None:
            ps = ppr.find(W + "pStyle")
            if ps is not None:
                sid = ps.get(W + "val") or ""
                style = styles.get(sid, sid)
        parts = []
        for node in p.iter():
            if node.tag == W + "t":
                parts.append(node.text or "")
            elif node.tag == W + "tab":
                parts.append("\t")
            elif node.tag in (W + "br", W + "cr"):
                parts.append("\n")
        out.append((style, "".join(parts)))
    return out


def heading_level(style: str) -> int:
    s = (style or "").lower().replace(" ", "")
    if s in ("title", "título", "titulo"):
        return 0
    m = re.match(r"^(heading|título|titulo|titre|überschrift|标题|عنوان)(\d)$", s)
    return int(m.group(2)) if m else -1


def split_chapters(paras: list) -> tuple:
    """(book title or '', [(chapter title, text)]). Chapters start at the
    document's top heading level, or at lines like 'Chapter 3'."""
    title = ""
    levels = [heading_level(s) for s, t in paras if t.strip()]
    used = sorted({lv for lv in levels if lv >= 1})
    top = used[0] if used else None
    chapters, cur_title, cur = [], None, []

    def flush():
        text = "\n".join(cur).strip("\n")
        if cur_title is not None or text.strip():
            chapters.append((cur_title, text))

    for style, text in paras:
        lv = heading_level(style)
        line = text.strip()
        if lv == 0 and not title and not chapters and not "".join(cur).strip():
            title = line
            continue
        starts = line and ((top is not None and lv == top) or (top is None and CHAPTER_RE.match(line)))
        if starts:
            flush()
            cur_title, cur = line, []
        else:
            cur.append(text)
    flush()
    if not chapters:
        return title, []
    out = []
    for i, (t, text) in enumerate(chapters):
        if t is None:
            if not text.strip():
                continue
            t = ""     # writing before the first heading: the client names it
        out.append((t, text))
    return title, out


def text_paragraphs(data: bytes, name: str) -> list:
    for enc in ("utf-8-sig", "utf-16", "cp1252", "latin-1"):
        try:
            raw = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    raw = norm_text(raw)
    paras = []
    for line in raw.split("\n"):
        m = re.match(r"^(#{1,3})\s+(.*)$", line) if name.endswith(".md") else None
        if m:
            paras.append((f"heading{len(m.group(1))}", m.group(2)))
        else:
            paras.append(("", line))
    return paras


def parse_upload(data: bytes, name: str) -> tuple:
    name = (name or "").lower()
    if name.endswith(".docx") or data[:2] == b"PK":
        paras = docx_paragraphs(data)
    elif name.endswith((".txt", ".md", ".text")) or not name:
        paras = text_paragraphs(data, name)
    else:
        raise Bad(400, "type")
    title, chapters = split_chapters(paras)
    if not chapters:
        whole = "\n".join(t for s, t in paras).strip("\n")
        if not whole.strip():
            raise Bad(400, "empty")
        chapters = [("", whole)]
    base = re.sub(r"\.(docx|txt|md|text)$", "", os.path.basename(name or ""), flags=re.I)
    return clean_title(title or base.replace("_", " ")), chapters


def key(title: str) -> str:
    return re.sub(r"\W+", "", (title or "").lower())


def plan_import(book, chapters: list) -> list:
    existing = {}
    if book:
        for cid in book["chapters"]:
            try:
                meta = load_chapter(book["id"], cid)
            except Bad:
                continue
            existing.setdefault(key(meta.get("title")), (cid, meta))
    plan = []
    for i, (title, text) in enumerate(chapters):
        text = norm_text(text)
        item = {"index": i, "title": title, "words": words(text), "status": "new"}
        hit = existing.get(key(title)) if title else None
        if hit:
            cid, meta = hit
            last = latest(meta)
            same = last and version_text(book["id"], cid, last["n"]).strip() == text.strip()
            item.update(status="same" if same else "changed", chapter=cid)
        plan.append(item)
    return plan


def do_import(data: bytes, name: str, bid: str, commit: bool, title: str, untitled: str = "", doc: str = "") -> dict:
    found_title, chapters = parse_upload(data, name)
    with LOCK:
        book = load_book(bid) if bid else None
        plan = plan_import(book, chapters)
        result = {"title": book["title"] if book else found_title, "chapters": plan,
                  "words": sum(p["words"] for p in plan)}
        if not commit:
            return result
        if not book:
            book = create_book(clean_title(title, found_title or "Untitled"))
        for item, (ctitle, text) in zip(plan, chapters):
            text = norm_text(text)
            ctitle = ctitle or ""
            if item["status"] == "same":
                continue
            if item["status"] == "changed":
                meta = load_chapter(book["id"], item["chapter"])
                add_version(book["id"], meta, text, "import", file=os.path.basename(name or "")[:120])
            else:
                n = len(book["chapters"]) + 1
                fallback = (untitled or "Chapter {n}").replace("{n}", str(n))
                create_chapter(book, ctitle or fallback, text, "import",
                               file=os.path.basename(name or "")[:120])
                book = load_book(book["id"])
        checkpoint(book["id"], "import", os.path.basename(name or "")[:80])
        mark_imported(doc)
        result["book"] = book["id"]
        return result


def docx_bytes(title: str, chapters: list) -> bytes:
    def para(text, style=None):
        ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
        runs = []
        for i, piece in enumerate(text.split("\t")):
            if i:
                runs.append("<w:r><w:tab/></w:r>")
            if piece:
                runs.append(f'<w:r><w:t xml:space="preserve">{html.escape(piece, quote=False)}</w:t></w:r>')
        return f"<w:p>{ppr}{''.join(runs)}</w:p>"

    body = [para(title, "Title")]
    for i, (ctitle, text) in enumerate(chapters):
        p = para(ctitle, "Heading1")
        if i:
            p = p.replace("<w:pPr>", '<w:pPr><w:pageBreakBefore/>', 1)
        body.append(p)
        for line in text.split("\n"):
            body.append(para(line))
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
           + "".join(body) +
           '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" '
           'w:left="1440" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr></w:body></w:document>')
    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
              '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Georgia" w:hAnsi="Georgia" w:cs="Arial"/>'
              '<w:sz w:val="24"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="160" '
              'w:line="360" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
              '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
              '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/>'
              '<w:pPr><w:spacing w:after="480"/><w:jc w:val="center"/></w:pPr><w:rPr><w:b/><w:sz w:val="52"/></w:rPr></w:style>'
              '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/>'
              '<w:pPr><w:keepNext/><w:spacing w:before="240" w:after="240"/><w:outlineLvl w:val="0"/></w:pPr>'
              '<w:rPr><w:b/><w:sz w:val="36"/></w:rPr></w:style></w:styles>')
    ctypes = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
              '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
              '<Default Extension="xml" ContentType="application/xml"/>'
              '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
              '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
              '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>')
    doc_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
                '</Relationships>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ctypes)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", doc)
        z.writestr("word/styles.xml", styles)
        z.writestr("word/_rels/document.xml.rels", doc_rels)
    return buf.getvalue()


def book_text(bid: str):
    book = load_book(bid)
    chapters = []
    for cid in book["chapters"]:
        try:
            meta = load_chapter(bid, cid)
        except Bad:
            continue
        last = latest(meta)
        chapters.append((meta.get("title", ""), version_text(bid, cid, last["n"]) if last else ""))
    return book, chapters


def file_name(title: str, ext: str) -> str:
    base = re.sub(r'[\\/:*?"<>|\r\n]+', " ", title).strip() or "Book"
    stamp = datetime.date.today().isoformat()
    return f"{base} {stamp}.{ext}"


# ── HTTP ─────────────────────────────────────────────────────────────────────

TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png"}


class Handler(BaseHTTPRequestHandler):
    server_version = "SudoBook"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # quiet; errors still reach the journal
        pass

    # helpers
    def send(self, code, body: bytes, ctype: str, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def json(self, obj, code=200):
        self.send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def body(self) -> bytes:
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_UPLOAD:
            raise Bad(413, "too big")
        return self.rfile.read(n) if n else b""

    def body_json(self) -> dict:
        raw = self.body()
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            raise Bad(400, "bad json")
        if not isinstance(data, dict):
            raise Bad(400, "bad json")
        return data

    def route(self):
        url = urllib.parse.urlparse(self.path)
        q = {k: v[-1] for k, v in urllib.parse.parse_qs(url.query).items()}
        parts = [p for p in url.path.split("/") if p]
        m = self.command
        if not parts or parts[0] != "api":
            return self.static(url.path)
        p = parts[1:]
        with LOCK:
            if p == ["books"] and m == "GET":
                return self.json({"books": list_books(), "imported_documents": imported_docs()})
            if p == ["books"] and m == "POST":
                b = create_book(self.body_json().get("title"))
                return self.json(book_summary(b))
            if p == ["import"] and m == "POST":
                data = self.body()
                if not data:
                    raise Bad(400, "empty")
                return self.json(do_import(data, q.get("name", ""), q.get("book", ""),
                                           q.get("commit") == "1", q.get("title", ""),
                                           q.get("untitled", "")[:60], q.get("doc", "")))
            if len(p) >= 2 and p[0] == "books":
                return self.book_route(p[1], p[2:], m, q)
        raise Bad(404, "not found")

    def book_route(self, bid, p, m, q):
        if not p:
            book = load_book(bid)
            if m == "GET":
                s = book_summary(book)
                s["removed"] = removed_summary(book)
                s["suggestions"] = len([c for c in book["chapters"] if os.path.exists(suggestion_path(bid, c))])
                s["polish"] = polish_status(bid)
                s["checkpoints"] = len(load_checkpoints(bid))
                s["notes"] = notes_summary(bid)
                s["notes_dismissed"] = book.get("notes_dismissed", [])
                return self.json(s)
            if m in ("PATCH", "POST"):
                body = self.body_json()
                if "title" in body:
                    book["title"] = clean_title(body["title"], book["title"])
                save_book(book)
                return self.json(book_summary(book))
        if p == ["text"] and m == "GET":
            # The whole book in one go, for reading and editing it as one.
            book = load_book(bid)
            out = []
            for cid in book["chapters"]:
                try:
                    meta = load_chapter(bid, cid)
                except Bad:
                    continue
                last = latest(meta)
                out.append({"id": cid, "title": meta.get("title", ""),
                            "text": version_text(bid, cid, last["n"]) if last else "",
                            "version": last["n"] if last else None,
                            "suggestion": os.path.exists(suggestion_path(bid, cid))})
            return self.json({"title": book["title"], "chapters": out})
        if p == ["notes"] and m == "GET":
            notes = read_json(notes_path(bid))
            return self.json({"notes": notes, "dismissed": load_book(bid).get("notes_dismissed", [])})
        if p == ["notes"] and m == "POST":
            body = self.body_json()
            text = str(body.get("text") or "").strip()[:80_000]
            if not text:
                raise Bad(400, "text")
            notes = {"text": text, "name": clean_title(body.get("name"))[:120], "kind": body.get("kind") or "",
                     "when": int(body.get("when") or 0), "source": str(body.get("id") or "")[:40],
                     "state": "reading", "items": [], "created": now()}
            write_json(notes_path(bid), notes)
            threading.Thread(target=read_notes, args=(bid,), daemon=True).start()
            return self.json({"notes": notes_summary(bid)})
        if p == ["notes", "again"] and m == "POST":
            notes = read_json(notes_path(bid))
            if not notes:
                raise Bad(404, "no notes")
            notes.update(state="reading", error="")
            write_json(notes_path(bid), notes)
            threading.Thread(target=read_notes, args=(bid,), daemon=True).start()
            return self.json({"notes": notes_summary(bid)})
        if p == ["notes", "dismiss"] and m == "POST":
            book = load_book(bid)
            nid = str(self.body_json().get("id") or "")[:40]
            if nid and nid not in book.setdefault("notes_dismissed", []):
                book["notes_dismissed"].append(nid)
                save_book(book)
            return self.json({"ok": True})
        if p == ["polish"] and m == "GET":
            return self.json({"polish": polish_status(bid)})
        if p == ["polish"] and m == "POST":
            body = self.body_json()
            how = body.get("how") if body.get("how") in POLISH_HOW else "light"
            note = str(body.get("note") or "").strip()[:1200]
            if how == "custom" and not note:
                raise Bad(400, "note")
            book = load_book(bid)
            want = body.get("chapters")
            chapters = [c for c in book["chapters"] if not want or c in want]
            per_chapter = {}
            if how == "notes":
                notes = read_json(notes_path(bid)) or {}
                per_chapter = {c: notes_for(notes, c) for c in chapters}
                chapters = [c for c in chapters if per_chapter[c]]
            if not chapters:
                raise Bad(400, "no chapters")
            job = read_json(polish_path(bid))
            if job and job.get("state") == "running":
                raise Bad(409, "running")
            checkpoint(bid, "polish")
            job = {"id": new_id(), "state": "running", "how": how, "note": note, "chapters": chapters,
                   "notes": per_chapter, "done": [], "failed": {}, "started": now()}
            write_json(polish_path(bid), job)
            start_runner(bid)
            return self.json({"polish": polish_status(bid)})
        if p == ["polish", "stop"] and m == "POST":
            job = read_json(polish_path(bid))
            if job and job.get("state") == "running":
                job["state"], job["finished"] = "stopped", now()
                write_json(polish_path(bid), job)
            return self.json({"polish": polish_status(bid)})
        if p == ["suggestions"] and m == "GET":
            return self.json({"suggestions": suggestions(bid)})
        if p == ["suggestions", "keep-all"] and m == "POST":
            checkpoint(bid, "before-keep")
            kept = 0
            for c in load_book(bid)["chapters"]:
                if os.path.exists(suggestion_path(bid, c)):
                    keep_suggestion(bid, c)
                    kept += 1
            return self.json({"kept": kept})
        if p == ["checkpoints"] and m == "GET":
            cps = load_checkpoints(bid)
            return self.json({"checkpoints": [{k: c.get(k) for k in ("id", "created", "kind", "label", "words")}
                                              for c in reversed(cps)]})
        if p == ["checkpoints"] and m == "POST":
            cp = checkpoint(bid, "manual", self.body_json().get("label", ""))
            return self.json({"id": cp["id"]})
        if len(p) >= 2 and p[0] == "checkpoints":
            cp = next((c for c in load_checkpoints(bid) if c["id"] == p[1]), None)
            if not cp:
                raise Bad(404, "no such checkpoint")
            if len(p) == 2 and m == "GET":
                return self.json({"checkpoint": {k: cp.get(k) for k in ("id", "created", "kind", "label", "words")},
                                  "changes": checkpoint_changes(bid, cp)})
            if p[2:] == ["restore"] and m == "POST":
                return self.json({"changed": restore_checkpoint(bid, cp)})
        if p == ["chapters"] and m == "POST":
            body = self.body_json()
            meta = create_chapter(load_book(bid), body.get("title"), body.get("text", ""))
            return self.json(chapter_summary(bid, meta["id"]))
        if p == ["order"] and m == "POST":
            book = load_book(bid)
            order = [c for c in self.body_json().get("chapters", []) if c in book["chapters"]]
            if sorted(order) != sorted(book["chapters"]):
                raise Bad(409, "order mismatch")
            book["chapters"] = order
            save_book(book)
            return self.json({"ok": True})
        if len(p) == 2 and p[0] == "export" and m == "GET":
            book, chapters = book_text(bid)
            if p[1] == "docx":
                data = docx_bytes(book["title"], chapters)
                ctype = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                name = file_name(book["title"], "docx")
            elif p[1] == "txt":
                parts = [book["title"], ""]
                for t, text in chapters:
                    parts += ["", t, "", text, ""]
                data = "\n".join(parts).encode("utf-8")
                ctype = "text/plain; charset=utf-8"
                name = file_name(book["title"], "txt")
            else:
                raise Bad(404, "not found")
            disp = "attachment; filename=\"book.%s\"; filename*=UTF-8''%s" % (p[1], urllib.parse.quote(name))
            return self.send(200, data, ctype, {"Content-Disposition": disp})
        if len(p) >= 2 and p[0] == "chapters":
            return self.chapter_route(bid, p[1], p[2:], m, q)
        raise Bad(404, "not found")

    def chapter_route(self, bid, cid, p, m, q):
        book = load_book(bid)
        if cid not in book["chapters"] and cid not in book["removed"]:
            raise Bad(404, "no such chapter")
        if not p and m == "GET":
            meta = load_chapter(bid, cid)
            last = latest(meta)
            return self.json({"id": cid, "title": meta.get("title", ""), "book": book["title"],
                              "removed": cid in book["removed"],
                              "position": book["chapters"].index(cid) + 1 if cid in book["chapters"] else 0,
                              "count": len(book["chapters"]),
                              "text": version_text(bid, cid, last["n"]) if last else "",
                              "version": last, "versions": meta["versions"]})
        if not p and m in ("PUT", "POST"):   # POST: the page's last save as it closes
            body = self.body_json()
            out = save_writing(bid, cid, body.get("text", ""), body.get("base"), body.get("title"))
            return self.json(out)
        if p == ["text"] and m == "POST":
            # For the owner's agent: the raw body becomes a new version.
            raw = self.body()
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                raise Bad(400, "not utf-8")
            meta = load_chapter(bid, cid)
            source = "agent" if q.get("source", "agent") == "agent" else "edit"
            v = add_version(bid, meta, norm_text(text), source, label=clean_title(q.get("label", ""))[:80])
            return self.json({"version": v})
        if p == ["suggestion"] and m == "GET":
            sug = load_suggestion(bid, cid)
            if not sug:
                raise Bad(404, "no suggestion")
            meta = load_chapter(bid, cid)
            last = latest(meta)
            out = diff(version_text(bid, cid, last["n"]) if last else "", sug["text"])
            out.update(title=meta.get("title", ""), how=sug.get("how"), created=sug.get("created"),
                       edited_since=bool(last and last["n"] != sug.get("base")))
            return self.json(out)
        if p == ["suggestion", "keep"] and m == "POST":
            return self.json({"version": keep_suggestion(bid, cid)})
        if p == ["suggestion", "leave"] and m == "POST":
            settle_suggestion(bid, cid, "left")
            return self.json({"ok": True})
        if p == ["title"] and m == "POST":
            meta = load_chapter(bid, cid)
            meta["title"] = clean_title(self.body_json().get("title"), meta["title"])
            save_chapter(bid, meta)
            return self.json({"title": meta["title"]})
        if p == ["remove"] and m == "POST":
            if cid in book["chapters"]:
                book["chapters"].remove(cid)
                book["removed"].append(cid)
                save_book(book)
            return self.json({"ok": True})
        if p == ["bring-back"] and m == "POST":
            if cid in book["removed"]:
                book["removed"].remove(cid)
                book["chapters"].append(cid)
                save_book(book)
            return self.json({"ok": True})
        if p == ["diff"] and m == "GET":
            meta = load_chapter(bid, cid)
            a = find_version(meta, q.get("a"))
            b = find_version(meta, q.get("b"))
            out = diff(version_text(bid, cid, a["n"]), version_text(bid, cid, b["n"]))
            out.update(a=a, b=b)
            return self.json(out)
        if len(p) >= 2 and p[0] == "versions":
            meta = load_chapter(bid, cid)
            v = find_version(meta, p[1])
            if len(p) == 2 and m == "GET":
                return self.json({"version": v, "text": version_text(bid, cid, v["n"])})
            if p[2:] == ["restore"] and m == "POST":
                text = version_text(bid, cid, v["n"])
                last = latest(meta)
                if last and version_text(bid, cid, last["n"]) == text:
                    return self.json({"version": last, "same": True})
                nv = add_version(bid, meta, text, "restore", restored_from=v["n"])
                return self.json({"version": nv})
            if p[2:] == ["label"] and m == "POST":
                label = clean_title(self.body_json().get("label"))[:80]
                if label:
                    v["label"] = label
                else:
                    v.pop("label", None)
                save_chapter(bid, meta)
                return self.json({"version": v})
        raise Bad(404, "not found")

    def static(self, path):
        if self.command not in ("GET", "HEAD"):
            raise Bad(405, "method")
        name = path.strip("/") or "index.html"
        if name.startswith("static/"):
            name = name[len("static/"):]
        full = os.path.normpath(os.path.join(STATIC, name))
        if not full.startswith(STATIC + os.sep) or not os.path.isfile(full):
            full = os.path.join(STATIC, "index.html")   # one page; the app routes itself
        ext = os.path.splitext(full)[1]
        with open(full, "rb") as fh:
            self.send(200, fh.read(), TYPES.get(ext, "application/octet-stream"))

    def handle_any(self):
        try:
            self.route()
        except Bad as err:
            self.json({"error": str(err)}, err.code)
        except Exception as err:  # noqa: BLE001 - say what happened, keep serving
            print(f"error on {self.command} {self.path}: {err!r}", file=sys.stderr, flush=True)
            self.json({"error": "failed"}, 500)

    do_GET = do_POST = do_PUT = do_PATCH = do_HEAD = handle_any


def main():
    os.makedirs(BOOKS, exist_ok=True)
    readme = os.path.join(DATA, "README.txt")
    if not os.path.exists(readme):
        write_atomic(readme, __doc__.split("\n\n", 2)[2] if __doc__ else "")
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "9100"))
    resume_runs()
    srv = ThreadingHTTPServer((host, port), Handler)
    srv.daemon_threads = True
    print(f"Book on {host}:{port}, data in {DATA}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
