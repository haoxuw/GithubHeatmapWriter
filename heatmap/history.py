"""Only replace a contiguous, byte-reproducible tail of empty art commits."""
from collections import Counter
from datetime import date, datetime, timezone
import json
from tempfile import TemporaryDirectory

from . import github as gh
from .layout import normalize

PREFIX = "Heatmap art v1 "
MAIN = "refs/heads/main"


def git(folder, *args, data=b""):
    return gh.run(["git", "-c", "credential.helper=!gh auth git-credential",
                   "-c", "http.followRedirects=false", *args], folder, data)


def build(folder, base, pictures):
    """Build a reproducible branch in the isolated bare scratch repository."""
    if not pictures:
        return base
    stream = bytearray()
    first = True
    for year, (text, days) in sorted(pictures.items()):
        for day, count in sorted(days.items()):
            stamp = int(datetime(day.year, day.month, day.day, 12, tzinfo=timezone.utc).timestamp())
            for i in range(count):
                who = f"{gh.OWNER} <{gh.EMAIL}> {stamp+i} +0000"
                msg = PREFIX + json.dumps([day.isoformat(), text, i], ensure_ascii=True) + "\n"
                stream.extend((f"commit refs/heads/rendered\nauthor {who}\ncommitter {who}\n"
                               f"data {len(msg)}\n{msg}").encode())
                if first:
                    stream.extend(f"from {base}\n".encode())
                    first = False
                stream.extend(b"\n")
    stream.extend(b"done\n")
    git(folder, "update-ref", "-d", "refs/heads/rendered")
    git(folder, "fast-import", "--quiet", "--done", data=bytes(stream))
    tip = git(folder, "rev-parse", "refs/heads/rendered")
    if git(folder, "rev-parse", tip+"^{tree}") != git(folder, "rev-parse", base+"^{tree}"):
        raise RuntimeError("Artwork changed source files.")
    return tip


def inspect(folder, tip):
    pictures = {}
    base = None
    rows = git(folder, "log", "--first-parent", "--format=%H %s", tip)
    for row in rows.splitlines():
        oid, _, subject = row.partition(" ")
        if not subject.startswith(PREFIX):
            base = base or oid
            continue
        if base:
            raise RuntimeError("Source commits follow artwork. Refusing to rewrite them.")
        day, text, index = json.loads(subject[len(PREFIX):])
        d = date.fromisoformat(day)
        title, days = pictures.setdefault(d.year, (text, Counter()))
        if title != text or normalize(text) != text or not 0 <= index < 50:
            raise RuntimeError("Unrecognized artwork.")
        days[d] += 1
    if not base or build(folder, base, pictures) != tip:
        raise RuntimeError("Could not reproduce the exact artwork history. No changes made.")
    return base, pictures


def load(folder):
    gh.guard()
    git(folder, "init", "--bare", "--initial-branch=main", "--template=")
    git(folder, "fetch", "--no-tags", gh.URL+".git", MAIN)
    tip = git(folder, "rev-parse", "FETCH_HEAD")
    base, pictures = inspect(folder, tip)
    return tip, base, pictures


def transact(transform, write=False):
    with TemporaryDirectory(prefix="heatmap-") as folder:
        tip, base, pictures = load(folder)
        result = transform(pictures)
        if write:
            new = build(folder, base, pictures)
            if new != tip:
                # No generic remote, branch or force switch. The entire previously
                # fetched suffix had to match our generator byte for byte.
                gh.guard()
                git(folder, "push", "--porcelain", f"--force-with-lease={MAIN}:{tip}",
                    gh.URL+".git", f"{new}:{MAIN}")
                gh.guard()
                actual = git(folder, "ls-remote", gh.URL+".git", MAIN)
                if actual != f"{new}\t{MAIN}":
                    raise RuntimeError("Remote tip unconfirmed. Run verify before retrying.")
                print(f"Verified {gh.URL}/commit/{new}")
            else:
                print("No changes to publish.")
        return result
