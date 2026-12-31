"""Read-only previews and explicit, pinned publication."""
from collections import Counter
from datetime import date

from . import github as gh
from .history import transact
from .layout import normalize, display, plan


def _draw(year, text, write):
    text = normalize(text)
    user = gh.read("user")
    gh.activate(user)
    first, last = gh.period(year, date.fromisoformat(user["created_at"][:10]))
    if write and user["id"] != gh.USER_ID:
        raise RuntimeError("No canvas bound. Run heatmap init on your own account first.")
    counts, own = gh.public_days(first, last, user["id"])

    def apply(pictures):
        previous, old = pictures.get(year, (None, Counter()))
        baseline = counts - old
        if previous == text:
            print("Already drawn. No additional commits required.")
            return gh.URL
        p = plan(year, text, baseline, first, last)
        display(p, baseline)
        if old:
            print(f"Replacing {sum(old.values())} previous art commits for {year}.")
        if write:
            if not p.commits:
                raise ValueError("Existing activity covers every stroke. Nothing to add.")
            pictures[year] = (text, Counter(p.additions))
            return gh.URL
        return p

    if user["id"] == gh.USER_ID:
        return transact(apply, write)
    return apply({})


def changeHeatmap(year: int, text: str) -> str:
    """Publish or replace a year. Identical requests leave the branch untouched."""
    return _draw(year, text, True)


def previewHeatmap(year: int, text: str):
    return _draw(year, text, False)


def removeHeatmap(year: int):
    """Remove this year's generated suffix entries only."""
    gh.activate(gh.read("user"))
    return transact(lambda pictures: pictures.pop(year, None), True)


def verify(year):
    gh.activate(gh.read("user"))
    def check(pictures):
        if year not in pictures:
            raise ValueError("No managed art for this year.")
        title, days = pictures[year]
        user = gh.read("user")
        _, visible = gh.public_days(*gh.period(year, date.fromisoformat(user["created_at"][:10])),
                                    gh.USER_ID)
        missing = days - visible
        print(f"{title} in Git. GitHub reports at least the planned counts on "
              f"{len(days)-len(missing)}/{len(days)} dates for this repository.")
        if missing:
            print("Indexing or attribution pending. Check again within 24 hours.")
        return not missing
    return transact(check)
