"""Which copying errors survived? Compare corrected and uncorrected slips in early Greek manuscripts.

  python3 scripts/scribal_errors.py fetch     download the three pinned sources into raw/
  python3 scripts/scribal_errors.py extract   list the errors and what happened to them (no language model)
  python3 scripts/scribal_errors.py score     add predictability scores and write research/scribal-errors/events.tsv
  python3 scripts/scribal_errors.py report    recompute every published number from events.tsv, offline
  python3 scripts/scribal_errors.py figure    redraw docs/scribal-errors.svg from results.json, offline

Standard library only. Question, plan and results are in docs/SCRIBAL-ERRORS.md.
"""
import collections
import csv
import functools
import hashlib
import io
import json
import math
from pathlib import Path
import random
import re
import sys
import tarfile
import unicodedata
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "raw" / "scribal"
OUT = ROOT / "research" / "scribal-errors"
SOURCES = {
    "cntr": ("Center-for-New-Testament-Restoration/transcriptions", "97ed2359ff0dd785641ff013f1481117d1b77105"),
    "lxx": ("nathans/lxx-swete", "26bad3eb42bba98471d154c954e36a6f30a0279d"),
    "fathers": ("jtauber/apostolic-fathers", "a07f9207902d2a7a88aa3e7c8fb3671d7ef6f0ff"),
}
REFERENCE = "SR"  # CNTR's computed critical text, used as the ruler every witness is aligned to
EDITIONS = ("WH", "RP", "ST", "KJTR")
SYNOPTICS = {"40", "41", "42"}
SEED = 20261230


# --- Reading the transcriptions -------------------------------------------------------------------

def letters(text):
    """Lower-case Greek letters without accents, breathings or punctuation; final sigma as sigma."""
    text = unicodedata.normalize("NFD", text.lower()).replace("ς", "σ")
    return "".join(c for c in text if "α" <= c <= "ω")


ELIDED = dict(αλλ="αλλα", δ="δε", μετ="μετα", μεθ="μετα", κατ="κατα", καθ="κατα", επ="επι", εφ="επι",
              απ="απο", αφ="απο", υπ="υπο", υφ="υπο", παρ="παρα", αντ="αντι", ανθ="αντι", δι="δια",
              ουχ="ουκ", ουτ="ουτε", ουθ="ουτε", μητ="μητε", τουτ="τουτο", ουτω="ουτωσ")


def key(word, elide=True):
    """Collapse sound-alike spellings, elision, iota adscript and movable nu.

    What is left different after this step is a different word or form, not a spelling habit.
    """
    word = letters(word)
    word = re.sub(r"(?<=[ηω])ι$", "", ELIDED.get(word, word) if elide else word)
    word = word.replace("ει", "ι").replace("αι", "ε")
    word = re.sub(r"(.)\1", r"\1", word)
    return word[:-1] if len(word) > 3 and word[-2:] in ("εν", "ιν") else word


Token = collections.namedtuple("Token", "word sacred uncertain damaged corrected")


def token(raw, corrected=False):
    """Read one word in the Manuscript Encoding Specification used by CNTR."""
    body = re.sub(r"[\\|/]\d*|⋄\d+|[&*_+\-]", "", raw)
    body = body.replace("¯", "ν").replace("ϗ", "και").replace("\ue001", "μου")
    uncertain = any(c in body for c in "~^\ufffd[]")
    return Token(letters(body), "=" in body, uncertain or "$" in body, "%" in body, corrected)


def hands(text):
    """Return the verse as first written, as left by the first scribe, and as left by early correctors."""
    first, own, later = [], [], []
    group = {}

    def flush():
        if group:
            a = group.get("0", [])
            b = group.get("1", a)
            c = b
            for corrector in "abc":
                c = group.get(corrector, c)
            first.extend(a), own.extend(b), later.extend(c)
            group.clear()

    for label, inside, plain in re.findall(r"([0-9a-c])\{([^}]*)\}|(\S+)", text):
        if plain:
            flush()
            item = token(plain)
            if item.word or item.uncertain:
                first.append(item), own.append(item), later.append(item)
        else:
            if label in group:
                flush()
            group[label] = [t for t in (token(w, True) for w in inside.split()) if t.word or t.uncertain]
    flush()
    return first, own, later


@functools.lru_cache(maxsize=None)
def distance(a, b):
    """Letters to insert, delete or replace to turn one word into the other."""
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        new = [i]
        for j, y in enumerate(b, 1):
            new.append(min(row[j] + 1, new[-1] + 1, row[j - 1] + (x != y)))
        row = new
    return row[-1]


def align(witness, reference, gap=0.6):
    """Global word alignment. Returns (witness index or None, reference index or None) pairs."""
    head = 0
    while head < min(len(witness), len(reference)) and witness[head] == reference[head]:
        head += 1
    witness, reference = witness[head:], reference[head:]
    n, m = len(witness), len(reference)
    cost = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        cost[i][0] = i * gap
    for j in range(1, m + 1):
        cost[0][j] = j * gap
    swap = [[0.0] * m for _ in range(n)]
    for i, a in enumerate(witness):
        for j, b in enumerate(reference):
            swap[i][j] = 0.0 if a == b else 1.2 * distance(a, b) / max(len(a), len(b), 1)
            cost[i + 1][j + 1] = min(cost[i][j] + swap[i][j], cost[i][j + 1] + gap, cost[i + 1][j] + gap)
    pairs, i, j = [], n, m
    while i or j:
        if i and j and abs(cost[i][j] - cost[i - 1][j - 1] - swap[i - 1][j - 1]) < 1e-9:
            i, j = i - 1, j - 1
            pairs.append((i, j))
        elif i and abs(cost[i][j] - cost[i - 1][j] - gap) < 1e-9:
            i -= 1
            pairs.append((i, None))
        else:
            j -= 1
            pairs.append((None, j))
    shifted = [(None if i is None else i + head, None if j is None else j + head) for i, j in pairs[::-1]]
    return [(k, k) for k in range(head)] + shifted


# --- Sources --------------------------------------------------------------------------------------

def fetch():
    RAW.mkdir(parents=True, exist_ok=True)
    for name, (repo, commit) in SOURCES.items():
        target = RAW / f"{name}.tar.gz"
        if not target.exists():
            url = f"https://codeload.github.com/{repo}/tar.gz/{commit}"
            with urllib.request.urlopen(url, timeout=120) as reply:
                target.write_bytes(reply.read())
        print(name, commit[:12], len(files(name)), "files")


def files(name):
    """Map each path inside a source archive to its text, without unpacking it to disk."""
    out = {}
    with tarfile.open(RAW / f"{name}.tar.gz") as archive:
        for member in archive:
            if member.isfile() and member.name.endswith(".txt"):
                out[member.name.split("/", 1)[1]] = archive.extractfile(member).read().decode("utf-8", "replace")
    return out


def verses(text):
    rows = (line.split("\t", 1) for line in text.splitlines() if "\t" in line)
    return {ref: body for ref, body in rows if re.fullmatch(r"\d{8}", ref)}


def edition(text):
    """Words of a printed critical text; ˚ marks a word usually written as a sacred abbreviation."""
    return {ref: [(letters(w), "˚" in w) for w in re.split(r"[\s—–]+", body) if letters(w)]
            for ref, body in verses(text).items()}


# --- Errors and their fate ------------------------------------------------------------------------

def abbreviations(witnesses, reference):
    """Learn the usual expansion of each sacred abbreviation from the reference word beside it."""
    seen = collections.defaultdict(collections.Counter)
    for rows in witnesses.values():
        for ref, body in rows.items():
            sacred = {w for w, mark in reference.get(ref, ()) if mark}
            for layer in hands(body)[:1]:
                for t in layer:
                    if t.sacred and t.word:
                        for w in sacred:
                            if w[0] == t.word[0] and w[-1] == t.word[-1]:
                                seen[t.word][w] += 1
    return {short: counts.most_common(1)[0][0] for short, counts in seen.items()}


def extract():
    """List every word where one manuscript stands alone against the reference, with its later fate."""
    source = files("cntr")
    reference = edition(source[f"critical texts/{REFERENCE}.txt"])
    printed = {name: edition(source[f"critical texts/{name}.txt"]) for name in EDITIONS}
    witnesses = {p.split("/")[1][:-4]: verses(t) for p, t in source.items()
                 if p.startswith(("manuscripts/", "quotations/"))}
    expand = abbreviations(witnesses, reference)

    support = collections.defaultdict(lambda: collections.defaultdict(set))
    layers, balance = {}, collections.defaultdict(lambda: [0, 0])
    extra = collections.defaultdict(set)
    for name, rows in printed.items():
        for ref, words in rows.items():
            if ref in reference:
                target = [key(w) for w, _ in reference[ref]]
                mine = [key(w) for w, _ in words]
                for i, j in align(mine, target):
                    if i is not None and j is not None:
                        support[ref, j][mine[i]].add(name)
                    elif j is not None:
                        support[ref, j][""].add(name)
                    else:
                        extra[ref, mine[i]].add(name)
    for name, rows in witnesses.items():
        for ref, body in rows.items():
            if ref not in reference:
                continue
            target = [key(w) for w, _ in reference[ref]]
            previous = None
            for hand, items in enumerate(hands(body)):
                if items == previous:
                    layers[name, ref, hand] = layers[name, ref, hand - 1]
                    continue
                previous = items
                mine = [key(expand.get(t.word, t.word) if t.sacred else t.word) for t in items]
                pairs = align(mine, target)
                slots = {}
                for i, j in pairs:
                    if i is not None and j is not None:
                        slots[j] = (items[i], mine[i])
                        if not items[i].uncertain:
                            support[ref, j][mine[i]].add(name)
                    elif j is not None:
                        slots[j] = (None, "")
                        support[ref, j][""].add(name)
                    elif not items[i].uncertain:
                        extra[ref, mine[i]].add(name)
                layers[name, ref, hand] = slots

    events = []
    for (name, ref, hand), slots in layers.items():
        if hand:
            continue
        clean = "~" not in witnesses[name][ref] and "^" not in witnesses[name][ref]
        for j, (item, word) in slots.items():
            right = key(reference[ref][j][0])
            here = support[ref, j]
            others = here[right] - {name} - set(EDITIONS)
            if item is None:
                if clean and here[""] == {name} and len(others) >= 2:
                    balance[name][0] += 1
                continue
            if word == right or item.uncertain or item.sacred or reference[ref][j][1]:
                continue
            if here[word] != {name} or len(others) < 2:
                continue
            if key(item.word, elide=False) == key(reference[ref][j][0], elide=False):
                continue  # δι for δει is a sound-alike spelling, not the elided δια
            own = layers[name, ref, 1].get(j, (None, ""))[1]
            late = layers[name, ref, 2].get(j, (None, ""))[1]
            fate = "scribe" if own == right else "corrector" if late == right and own == word else \
                   "kept" if own == word and late == word else "other"
            events.append(dict(manuscript=name, verse=ref, slot=j, written=item.word,
                               expected=reference[ref][j][0], fate=fate, damaged=int(item.damaged),
                               edits=distance(word, right)))
        if clean:
            words = [t for t in (key(expand.get(t.word, t.word) if t.sacred else t.word)
                                 for t in hands(witnesses[name][ref])[0])]
            matched = collections.Counter(w for t, w in slots.values() if t)
            for w, count in (collections.Counter(words) - matched).items():
                if extra[ref, w] == {name}:
                    balance[name][1] += count
    return events, reference, dict(balance)


# --- Predictability -------------------------------------------------------------------------------

class Model:
    """Trigram model with Witten-Bell smoothing whose counts can leave out some books."""

    def __init__(self, books):
        self.books = books
        self.follow = collections.defaultdict(collections.Counter)
        self.part = {name: collections.defaultdict(collections.Counter) for name in books}
        for name, words in books.items():
            for i, word in enumerate(words):
                for size in range(3):
                    if i >= size:
                        history = tuple(words[i - size:i])
                        self.follow[history][word] += 1
                        self.part[name][history][word] += 1
        self.size = len(self.follow[()])
        self.cache = {}

    def counts(self, history, left_out):
        if (history, left_out) not in self.cache:
            found = self.follow.get(history, {})
            removed = [self.part[b][history] for b in left_out if b in self.part and history in self.part[b]]
            if removed:
                found = collections.Counter(found)
                for part in removed:
                    found.subtract(part)
                found = {w: c for w, c in found.items() if c > 0}
            self.cache[history, left_out] = (found, sum(found.values()), len(found))
        return self.cache[history, left_out]

    def p(self, word, history=(), left_out=()):
        found, total, kinds = self.counts(history, left_out)
        lower = self.p(word, history[1:], left_out) if history else 1 / (self.size + 1)
        return (found.get(word, 0) + kinds * lower) / (total + kinds) if total else lower

    def sentence(self, word, before, after, left_out):
        """Log2 probability of a word and the two words that follow it."""
        run = [*before, word, *after]
        start = len(before)
        return sum(math.log2(self.p(run[i], tuple(run[max(0, i - 2):i]), left_out))
                   for i in range(start, len(run)))


def training(reference):
    books = {}
    for path, text in files("lxx").items():
        if path.startswith("data/"):
            rows = (line.split(" ", 1) for line in text.splitlines() if " " in line)
            books["lxx:" + path[5:-4]] = [k for k in (key(r[1]) for r in rows) if k]
    for path, text in files("fathers").items():
        if path.startswith("texts/"):
            books["fathers:" + path[6:-4]] = [k for k in map(key, text.split()) if k]
    for ref in sorted(reference):
        books.setdefault(ref[:2], []).extend(key(w) for w, _ in reference[ref])
    return books


ALPHABET = "αβγδεζηθικλμνξοπρστυφχψω"


def neighbours(word, known):
    """Every known word one letter away."""
    out = set()
    for i in range(len(word) + 1):
        for c in ALPHABET:
            out.add(word[:i] + c + word[i:])
            if i < len(word):
                out.add(word[:i] + c + word[i + 1:])
        out.add(word[:i] + word[i + 1:])
    return sorted(w for w in out if w != word and w in known)


def score():
    events, reference, balance = extract()
    books = training(reference)
    model, bible_free = Model(books), Model({b: w for b, w in books.items() if len(b) > 2})
    known = {w for w, c in model.follow[()].items() if c >= 2}
    place = {}
    for ref in sorted(reference):
        for j, _ in enumerate(reference[ref]):
            place[ref, j] = len(place)
    order = {}
    for ref in sorted(reference):
        order.setdefault(ref[:2], []).extend((ref, j) for j in range(len(reference[ref])))
    index = {spot: (book, i) for book, spots in order.items() for i, spot in enumerate(spots)}
    rng = random.Random(SEED)
    events = [e for e in events if e["fate"] != "other"]
    for e in events:
        book, i = index[e["verse"], e["slot"]]
        e["_context"] = (books[book][max(0, i - 2):i], books[book][i + 1:i + 3])
    pool = collections.defaultdict(list)
    for e in events:
        pool[e["manuscript"]].append(e)
    for e in events:
        wrong, right = key(e["written"]), key(e["expected"])
        out = (e["verse"][:2],)
        before, after = e["_context"]

        def gain(a, b, context=(before, after), left=out, by=model):
            return by.sentence(a, *context, left) - by.sentence(b, *context, left)

        e["real"] = int(wrong in known)
        e["length"] = min(len(wrong), len(right))
        e["strict"] = int(strict(wrong) != strict(right))
        e["gain"] = gain(wrong, right)
        e["frequency"] = math.log2(model.p(wrong, (), out) / model.p(right, (), out))
        e["gain_no_nt"] = gain(wrong, right, left=(), by=bible_free)
        e["gain_no_synoptics"] = gain(wrong, right, left=("40", "41", "42")) if out[0] in SYNOPTICS else e["gain"]
        other = rng.choice(pool[e["manuscript"]])
        e["gain_elsewhere"] = gain(wrong, right, context=other["_context"])
        e["rank"] = e["rank_elsewhere"] = e["gain_neighbours"] = e["neighbours"] = ""
        if e["edits"] == 1 and e["real"]:
            rest = [w for w in neighbours(right, known) if w != wrong]
            e["neighbours"] = len(rest)
            if rest:
                gains = [gain(w, right) for w in rest]
                e["gain_neighbours"] = sum(gains) / len(gains)
                e["rank"] = rank(e["gain"], gains)
                away = [gain(w, right, context=other["_context"]) for w in rest]
                e["rank_elsewhere"] = rank(e["gain_elsewhere"], away)
        e["context"] = " ".join([*before, f"[{right}>{wrong}]", *after])
    OUT.mkdir(parents=True, exist_ok=True)
    fields = [f for f in events[0] if f != "_context"]
    with (OUT / "events.tsv").open("w", newline="") as stream:
        out = csv.DictWriter(stream, fields, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        out.writeheader()
        for e in sorted(events, key=lambda e: (e["manuscript"], e["verse"], e["slot"])):
            out.writerow({k: f"{v:.4f}" if isinstance(v, float) else v for k, v in e.items()})
    lines = [f"{name}\t{lost}\t{added}\n" for name, (lost, added) in sorted(balance.items())]
    (OUT / "omissions.tsv").write_text("manuscript\tomitted\tadded\n" + "".join(lines))
    print(len(events), "errors written;", len(known), "known forms;", sum(map(len, books.values())), "training words")


def rank(value, others):
    """Share of the other values below this one, counting ties as half."""
    return sum((o < value) + 0.5 * (o == value) for o in others) / len(others)


def strict(word):
    """A harsher levelling that also merges vowels which had come to sound alike."""
    return re.sub(r"οι|[ηυ]", "ι", word).replace("ω", "ο")


# --- Report ---------------------------------------------------------------------------------------

def load():
    with (OUT / "events.tsv").open() as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    for row in rows:
        for field in row:
            if field not in ("manuscript", "verse", "written", "expected", "fate", "context"):
                row[field] = float(row[field]) if row[field] else None
        row["kept"] = row["fate"] == "kept"
        row["chapter"] = row["manuscript"], row["verse"][:5]
    return rows


def gap(rows, value, stratum=lambda r: r["manuscript"]):
    """Mean for kept errors minus mean for caught errors, inside strata, weighted by n1*n0/(n1+n0)."""
    cells = collections.defaultdict(lambda: [[0.0, 0], [0.0, 0]])
    for r in rows:
        cell = cells[stratum(r)][r["kept"]]
        cell[0] += value(r)
        cell[1] += 1
    top = bottom = 0.0
    for (a, n0), (b, n1) in cells.values():
        if n0 and n1:
            weight = n0 * n1 / (n0 + n1)
            top += weight * (b / n1 - a / n0)
            bottom += weight
    return top / bottom if bottom else float("nan")


def interval(rows, statistic, rounds=2000):
    """95% interval from resampling whole chapters inside each manuscript."""
    rng = random.Random(SEED)
    chapters = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        chapters[r["manuscript"]][r["chapter"]].append(r)
    values = []
    for _ in range(rounds):
        sample = []
        for groups in chapters.values():
            blocks = list(groups.values())
            for block in rng.choices(blocks, k=len(blocks)):
                sample.extend(block)
        values.append(statistic(sample))
    values = sorted(v for v in values if v == v)
    return [values[int(0.025 * len(values))], values[int(0.975 * len(values)) - 1]]


def shuffled_p(rows, value, rounds=10000):
    """Two-sided p from shuffling caught and kept inside each manuscript."""
    rng = random.Random(SEED)
    groups = collections.defaultdict(list)
    for r in rows:
        groups[r["manuscript"]].append((value(r), r["kept"]))
    cells = []
    for items in groups.values():
        caught = sum(1 for _, kept in items if not kept)
        if 0 < caught < len(items):
            cells.append(([v for v, _ in items], caught))
    weights = [c * (len(v) - c) / len(v) for v, c in cells]

    def spread(pick):
        total = 0.0
        for (values, caught), weight in zip(cells, weights):
            low = pick(values, caught)
            total += weight * ((sum(values) - low) / (len(values) - caught) - low / caught)
        return total / sum(weights)

    observed = gap(rows, value)
    hits = sum(abs(spread(lambda v, c: sum(rng.sample(v, c)))) >= abs(observed) - 1e-12 for _ in range(rounds))
    return (hits + 1) / (rounds + 1)


def share(rows, test):
    return sum(map(test, rows)) / len(rows) if rows else float("nan")


def report():
    rows = load()
    real = [r for r in rows if r["real"]]
    main = [r for r in real if r["edits"] == 1 and r["manuscript"] != "05"]
    gain = lambda r: r["gain"]
    out = {}

    def test(name, sample, value=gain, stratum=lambda r: r["manuscript"], rounds=2000):
        out[name] = dict(caught=sum(not r["kept"] for r in sample), kept=sum(r["kept"] for r in sample),
                         difference=gap(sample, value, stratum),
                         interval=interval(sample, lambda s: gap(s, value, stratum), rounds))
        return out[name]

    test("main", main)["p"] = shuffled_p(main, gain)
    test("frequency part", main, lambda r: r["frequency"])
    test("context part", main, lambda r: r["gain"] - r["frequency"])
    ranked = [r for r in main if r["rank"] is not None]
    test("same sample as placebo A", ranked)
    test("placebo A: neighbour words", ranked, lambda r: r["gain_neighbours"])
    test("placebo B: another sentence", main, lambda r: r["gain_elsewhere"] - r["frequency"])
    test("all error sizes", [r for r in real if r["manuscript"] != "05"])
    test("trained without the New Testament", main, lambda r: r["gain_no_nt"])
    test("synoptic Gospels held out together", main, lambda r: r["gain_no_synoptics"])
    test("no damaged letters", [r for r in main if not r["damaged"]])
    test("within manuscript and book", main, stratum=lambda r: (r["manuscript"], r["verse"][:2]))
    test("words of three letters or more", [r for r in main if r["length"] >= 3])
    test("stricter spelling", [r for r in main if r["strict"]])
    test("with Codex Bezae", [r for r in real if r["edits"] == 1])
    big = [m for m, _ in collections.Counter(r["manuscript"] for r in main if not r["kept"]).most_common(9)]
    for name in big:
        test(f"without {name}", [r for r in main if r["manuscript"] != name])
    for name in big:
        test(f"only {name}", [r for r in main if r["manuscript"] == name])
    rule = {}
    for label, sample in (("caught", [r for r in main if not r["kept"]]), ("kept", [r for r in main if r["kept"]])):
        rule[label] = dict(errors=len(sample), right=share(sample, lambda r: r["gain"] > 0),
                           interval=interval(sample, lambda s: share(s, lambda r: r["gain"] > 0)))
        some = [r for r in sample if r["rank"] is not None]
        mean = lambda s: sum(r["rank"] for r in s) / len(s)
        rule[label].update(ranked=len(some), rank=mean(some), rank_interval=interval(some, mean))
    out["harder reading rule"] = rule
    caught = {}
    for name in ["P66", "all but 05"]:
        sample = [r for r in rows if (r["manuscript"] == name if name == "P66" else r["manuscript"] != "05")]
        caught[name] = {kind: dict(errors=sum(r["real"] == flag for r in sample),
                                   caught=share([r for r in sample if r["real"] == flag], lambda r: not r["kept"]))
                        for kind, flag in (("nonwords", 0), ("real words", 1))}
    away = [r for r in main if r["rank_elsewhere"] is not None]
    mean = lambda s: sum(r["rank_elsewhere"] for r in s) / len(s)
    pull = lambda s: sum(r["rank"] - r["rank_elsewhere"] for r in s) / len(s)
    after = {"rank in another sentence": mean(away), "rank gained from its own sentence": pull(away),
             "interval": interval(away, pull), "mean gain of errors": sum(map(gain, main)) / len(main),
             "mean gain of neighbour words": sum(r["gain_neighbours"] for r in away) / len(away)}
    easier = lambda r: float(r["gain"] > 0)
    after["easier share, kept minus caught"] = dict(difference=gap(main, easier), p=shuffled_p(main, easier),
                                                    interval=interval(main, lambda s: gap(s, easier)))
    habits = {("εαν", "αν"), ("εμ", "εν"), ("αλ", "αλλα"), ("κα", "κε"), ("εαυτ", "αυτ")}
    pairs = habits | {(b, a) for a, b in habits}
    plain = lambda r: not ({(key(r["written"]), key(r["expected"])), (key(r["written"])[:4], key(r["expected"])[:3]),
                            (key(r["written"])[:3], key(r["expected"])[:4])} & pairs)
    after["main, without common spelling habits"] = dict(
        kept=sum(r["kept"] and plain(r) for r in main), difference=gap(filter(plain, main), gain),
        interval=interval([r for r in main if plain(r)], lambda s: gap(s, gain)))
    for label, wanted in (("caught", False), ("kept", True)):
        s = [r for r in main if r["kept"] == wanted]
        after[f"log2 frequency of error over reference, {label}"] = dict(
            mean=sum(r["frequency"] for r in s) / len(s),
            interval=interval(s, lambda q: sum(r["frequency"] for r in q) / len(q)))
    after["rule right, trained without the New Testament"] = share(main, lambda r: r["gain_no_nt"] > 0)
    after["rule right by letters changed"] = {
        label: dict(errors=len(s), right=share(s, lambda r: r["gain"] > 0),
                    interval=interval(s, lambda q: share(q, lambda r: r["gain"] > 0)))
        for label, s in ((str(n) if n < 4 else "4 or more",
                          [r for r in real if r["manuscript"] != "05" and (r["edits"] == n or r["edits"] > n == 4)])
                         for n in (1, 2, 3, 4))}
    out["added after seeing the results"] = after
    out["known 1: nonsense is caught more"] = caught
    with (OUT / "omissions.tsv").open() as stream:
        balance = {r["manuscript"]: [int(r["omitted"]), int(r["added"])] for r in csv.DictReader(stream, delimiter="\t")}
    out["known 2: omitted and added words"] = {m: balance[m] for m in ("P45", "P46", "P47", "P66", "P72", "P75", "05")}
    return out


def figure():
    """Two static panels: does a kept error fit better, and does the harder-reading rule work?"""
    data = json.loads((OUT / "results.json").read_text())
    ink, soft, grid, blue = "#191919", "#666666", "#e4e4e4", "#257de0"
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 560" font-family="Helvetica, Arial, sans-serif">',
           "<title>Which copying errors survived</title>", '<rect width="720" height="560" fill="#ffffff"/>']

    def text(x, y, words, size=16, fill=ink, anchor="start", weight="normal"):
        out.append(f'<text x="{x:.0f}" y="{y:.0f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
                   f'font-weight="{weight}">{words}</text>')

    def panel(top, title, note, rows, low, high, mark, ticks, show):
        left, right = 300, 600
        at = lambda v: left + (v - low) / (high - low) * (right - left)
        text(24, top, title, 19, weight="bold")
        text(24, top + 24, note, 15, soft)
        bottom = top + 50 + 40 * len(rows)
        for tick in ticks:
            line, wide = (soft, 1.5) if tick == mark else (grid, 1)
            out.append(f'<line x1="{at(tick):.1f}" x2="{at(tick):.1f}" y1="{top + 42}" y2="{bottom}" '
                       f'stroke="{line}" stroke-width="{wide}"/>')
            text(at(tick), bottom + 20, show(tick), 14, soft, "middle")
        for n, (label, value, (a, b)) in enumerate(rows):
            y = top + 66 + 40 * n
            text(24, y + 5, label)
            out.append(f'<line x1="{at(a):.1f}" x2="{at(b):.1f}" y1="{y}" y2="{y}" stroke="{blue}" '
                       'stroke-width="2" stroke-linecap="round"/>')
            out.append(f'<circle cx="{at(value):.1f}" cy="{y}" r="5.5" fill="{blue}"/>')
            text(696, y + 5, show(value), anchor="end")

    bits = lambda v: f"{v:+.1f}".replace("-", "−") if v else "0"
    rows = [(label, data[name]["difference"], data[name]["interval"]) for label, name in
            (("All one-letter slips", "main"), ("Word frequency only", "frequency part"),
             ("Context only", "context part"), ("Placebo, neighbour words", "placebo A: neighbour words"))]
    panel(40, "Surviving errors did not clearly fit better",
          "Kept minus caught errors, in bits. Above zero, survivors fit better.", rows, -2, 2, 0,
          (-2, -1, 0, 1, 2), bits)
    percent = lambda v: f"{100 * v:.0f}%"
    rows = [(label, data["harder reading rule"][name]["right"], data["harder reading rule"][name]["interval"])
            for label, name in (("Slips somebody caught", "caught"), ("Slips nobody caught", "kept"))]
    panel(326, "The harder reading was usually the slip",
          "How often the harder of two readings was the reference word.", rows, 0, 1, 0.5,
          (0, 0.25, 0.5, 0.75, 1), percent)
    text(24, 510, "One-letter slips that made a real Greek word. Lines show 95% intervals.", 14, soft)
    text(24, 532, "CNTR transcriptions of manuscripts to about 400 AD, without Codex Bezae.", 14, soft)
    (ROOT / "docs" / "scribal-errors.svg").write_text("\n".join(out + ["</svg>"]) + "\n")


def rounded(value):
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [rounded(v) for v in value]
    return round(value, 4) if isinstance(value, float) else value


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "report"
    if command == "fetch":
        fetch()
    elif command == "extract":
        print(collections.Counter((e["fate"]) for e in extract()[0]))
    elif command == "score":
        score()
    elif command == "report":
        text = json.dumps(rounded(report()), indent=1, ensure_ascii=False) + "\n"
        (OUT / "results.json").write_text(text)
        print(text)
    elif command == "figure":
        figure()
    else:
        sys.exit(__doc__)
