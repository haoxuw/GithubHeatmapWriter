"""Deterministic, Sunday-first calendar typography. No network or Git access."""
from dataclasses import dataclass
from datetime import date, timedelta
import unicodedata

# Five rows encoded as bit masks. Outer blank columns are removed.
ROWS = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", (
    "25755 65656 34443 65556 74647 74644 34553 55755 72227 11152 "
    "55655 44447 55755 57775 25552 65644 25573 65655 34216 72222 "
    "55557 55552 55755 55255 55222 71247 75557 26227 61247 61216 "
    "55711 74616 34752 71122 75757 25716"
).split(), strict=True))
ROWS.update(dict(zip("!?.:,;+-=/'\"()[]<>_*|\\", (
    "11101 61202 00001 01010 00012 01012 02720 00700 07070 11244 "
    "11000 55000 12221 21112 32223 31113 12421 42124 00007 05250 11111 44211"
).split(), strict=True)))
ROWS.update({"M": (17,27,21,17,17), "N": (17,25,21,19,17),
             "W": (17,17,21,21,10), "X": (17,10,4,10,17),
             "Z": (31,2,4,8,31), "♥": (10,31,31,14,4),
             "#": (10,31,10,31,10), "&": (8,20,8,21,10),
             "@": (14,17,23,20,14), "%": (17,2,4,8,17),
             "$": (7,10,7,2,14), "^": (2,5,0,0,0),
             "~": (0,0,9,22,0), "{": (3,2,4,2,3), "}": (6,2,1,2,6),
             "\x60": (2,1,0,0,0), "★": (4,31,14,10,17)})
LIMIT = 2000
TALL = {"W": (17,17,17,21,21,21,10), "R": (6,5,5,6,5,5,5),
        "O": (6,9,9,9,9,9,6), "D": (14,9,9,9,9,9,14),
        "E": (15,8,8,14,8,8,15), "L": (4,4,4,4,4,4,7),
        "H": (9,9,9,15,9,9,9), "S": (7,8,8,6,1,1,14)}


def normalize(text):
    if not isinstance(text, str):
        raise TypeError("Expected a string")
    value = " ".join(text.split()).replace("\ufe0f", "").replace("❤", "♥")
    value = unicodedata.normalize("NFC", value).upper()
    if not 1 <= len(value) <= 13:
        raise ValueError("Use 1 to 13 characters including spaces.")
    missing = sorted(set(value) - ROWS.keys() - {" "})
    if missing:
        raise ValueError("Unsupported characters: " + " ".join(missing))
    return value


def start(year):
    first = date(year, 1, 1)
    return first - timedelta((first.weekday() + 1) % 7)


def glyph(ch, tall, extra):
    if ch == " ":
        return [0] * (2 + extra)
    bits = list(map(int, ROWS[ch]))
    if tall:
        bits = TALL.get(ch, [bits[i] for i in (0, 1, 1, 2, 3, 3, 4)])
    cols = [sum(1 << y for y, row in enumerate(bits) if row & (1 << x))
            for x in reversed(range(max(bits).bit_length()))]
    while not cols[-1]:
        cols.pop()
    if extra and len(cols) >= 3:
        # Stretch straight strokes evenly without adding gaps in diagonals.
        n = len(cols) + extra
        cols = [cols[int((i + 0.5) * len(cols) / n)] for i in range(n)]
    return cols


@dataclass(frozen=True)
class Plan:
    year: int
    text: str
    pixels: frozenset[date]
    additions: dict[date, int]
    width: int
    noise: int
    target: int

    @property
    def commits(self):
        return sum(self.additions.values())


def plan(year, text, counts, first, last):
    text = normalize(text)
    origin = start(year)
    weeks = 1 + (last - origin).days // 7
    active = {d: n for d, n in counts.items() if first <= d <= last and n}
    best = None
    for tall in (True, False):
        height = 7 if tall else 5
        for extra in range(4):
            letters = [glyph(ch, tall, extra) for ch in text]
            for gap in range(1, 6):
                cols = []
                for letter in letters:
                    if cols:
                        cols.extend([0] * gap)
                    cols.extend(letter)
                width = len(cols)
                if width > weeks:
                    break
                mask = [x * 7 + y for x, col in enumerate(cols)
                        for y in range(height) if col & (1 << y)]
                for x in range(weeks - width + 1):
                    corner = origin + timedelta(7 * x)
                    for y in range(8 - height):
                        base = corner + timedelta(y)
                        if base + timedelta(mask[0]) < first or base + timedelta(mask[-1]) > last:
                            continue
                        pixels = frozenset(base + timedelta(i) for i in mask)
                        noise = [n for d, n in active.items() if d not in pixels
                                 and 0 <= (d - corner).days < width * 7
                                 and y <= (d - corner).days % 7 < y + height]
                        # Penalize interference and cost, favor readable size and full width.
                        # Model contrast by counts, never assume an exact GitHub color.
                        for target in (1, 2, 4, 8, 12, 16, 24, 32, 40, 50):
                            cost = target * len(pixels) - sum(
                                min(target, n) for d, n in active.items() if d in pixels)
                            if cost > LIMIT:
                                break
                            interference = sum(min(1, n / target) for n in noise)
                            score = (width / weeks + .06 * height - .025 * extra
                                     - .024 * (gap - 1) - 2 * interference / len(pixels)
                                     - cost / 2500)
                            rank = (round(score, 8), -abs(2*x + width - weeks),
                                    -abs(2*y + height - 7), -cost)
                            if best is None or rank > best[0]:
                                adds = {d: target - active.get(d, 0) for d in sorted(pixels)
                                        if active.get(d, 0) < target}
                                best = rank, Plan(year, text, pixels, adds, width,
                                                  len(noise), target)
    if best is None:
        raise ValueError("Text does not fit the available dates. Try shorter text or a past year.")
    return best[1]


def display(p, counts):
    origin = start(p.year)
    print(f"{p.year}   {p.text}   {p.width} weeks   {p.commits} new commits")
    for y, label in enumerate("Sun Mon Tue Wed Thu Fri Sat".split()):
        line = []
        for x in range(54):
            d = origin + timedelta(7*x+y)
            line.append(" " if d.year != p.year else "#" if d in p.additions
                        else "@" if d in p.pixels else "+" if counts.get(d) else ".")
        print(label, "".join(line).rstrip())
    print("# new   @ reused   + existing   . blank")
    print(f"{p.noise} other active squares in the text area. Target {p.target} per stroke.")
