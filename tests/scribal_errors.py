"""Offline checks for scripts/scribal_errors.py. No download needed."""
import json
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import scribal_errors as s

# Transcription markup: first hand, the scribe's own correction, a later corrector.
first, own, later = s.hands("ινα 0{} 1{} a{~προσ ~αυτον} 0{συσ} 1{συ τισ} a{συ τισ} ε%/ι")
assert [t.word for t in first] == ["ινα", "συσ", "ει"]
assert [t.word for t in own] == ["ινα", "συ", "τισ", "ει"]
assert [t.word for t in later] == ["ινα", "προσ", "αυτον", "συ", "τισ", "ει"]
assert later[1].uncertain and not later[0].uncertain and first[2].damaged
assert s.token("/=θυ").sacred and s.token("λογο¯").word == "λογον"

# Spelling habits collapse. Different words stay apart.
assert s.key("εἶπεν") == s.key("ιπε") and s.key("καί") == s.key("κε") and s.key("ἀλλ’") == s.key("αλλα")
assert s.key("τηι") == s.key("τῇ") and s.key("ἡμῶν") != s.key("ὑμῶν")
assert s.key("δει", elide=False) == s.key("δι", elide=False)

# Alignment finds an omission and a substitution.
assert s.align(list("abd"), list("abcd")) == [(0, 0), (1, 1), (None, 2), (2, 3)]
assert s.align(["ο", "λογον", "ην"], ["ο", "λογοσ", "ην"]) == [(0, 0), (1, 1), (2, 2)]
assert s.distance("λογον", "λογοσ") == 1

# The model is a probability distribution, also when a book is left out.
model = s.Model({"x": "α β α γ α β".split(), "y": "α δ α δ".split()})
for left_out in ((), ("y",), ("x",)):
    for history in ((), ("α",), ("β", "α")):
        total = sum(model.p(w, history, left_out) for w in ("α", "β", "γ", "δ", "new"))
        assert abs(total - 1) < 1e-9, (left_out, history, total)
assert model.p("β", ("α",), ("y",)) > model.p("β", ("α",))

# The statistics recover a planted difference and find none in noise.
rng = random.Random(1)
rows = [dict(manuscript=m, kept=i % 4 > 0, chapter=(m, i // 10), gain=rng.gauss(0, 1), n=i)
        for m in "AB" for i in range(200)]
assert abs(s.gap(rows, lambda r: r["gain"] + 2 * r["kept"]) - s.gap(rows, lambda r: r["gain"]) - 2) < 1e-9
assert s.shuffled_p(rows, lambda r: r["gain"] + 2 * r["kept"], 200) < 0.01
low, high = s.interval(rows, lambda q: s.gap(q, lambda r: r["gain"]), 200)
assert low < 0 < high
# A manuscript-wide difference in catching and difficulty is not mistaken for a filter.
skew = [dict(manuscript=m, kept=i < k, gain=g) for m, k, g in (("A", 90, 5.0), ("B", 10, 0.0)) for i in range(100)]
assert s.gap(skew, lambda r: r["gain"]) == 0

# The published numbers follow from the published table.
saved = json.loads((s.OUT / "results.json").read_text())
main = [r for r in s.load() if r["real"] and r["edits"] == 1 and r["manuscript"] != "05"]
assert sum(r["kept"] for r in main) == saved["main"]["kept"]
assert sum(not r["kept"] for r in main) == saved["main"]["caught"]
assert abs(s.gap(main, lambda r: r["gain"]) - saved["main"]["difference"]) < 1e-3
for name, kept in (("caught", False), ("kept", True)):
    group = [r for r in main if r["kept"] == kept]
    assert abs(s.share(group, lambda r: r["gain"] > 0) - saved["harder reading rule"][name]["right"]) < 1e-3
print("PASS scribal errors ·", len(main), "one-letter slips")
