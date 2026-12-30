# Which copying errors survived?

Scribes made slips. Some were caught and fixed on the page. Others were left. We asked whether the errors that escaped fit their sentence better than the errors that were caught. In early Greek New Testament manuscripts we found no clear sign of that.

A second result is firmer. When a slip changed one letter and made a real Greek word, the harder reading was usually the slip. The easier reading was the reference word about two times in three.

![Two panels. Kept errors score 0.7 bits above caught errors with an interval that includes zero. The harder reading is the reference word 31% of the time for caught slips and 34% for kept slips.](scribal-errors.svg)

## Why ask

Textual critics often prefer the harder reading, *lectio difficilior*. The usual reason is that copyists drift toward easier words. Direct evidence is hard to find, because we seldom know which of two readings came first. A manuscript that shows both a slip and its correction gives that direction on the page.

It also allows a test of a different explanation. Perhaps scribes slip in every direction and catch the slips that sound wrong. The errors we inherit would then look smooth because the rough ones were removed. We wrote down [the question, method and predictions](../research/scribal-errors/PLAN.md) before scoring any error.

## Data and method

The [Center for New Testament Restoration](https://github.com/Center-for-New-Testament-Restoration/transcriptions) (CNTR) transcribes Greek witnesses to about 400 AD. It records what the scribe first wrote and what the scribe or an early corrector changed.

1. Align each witness to the CNTR reference text word by word. Level spellings that sounded alike.
2. Keep each word where one manuscript, as first written, stands alone and at least two other witnesses support the reference.
3. Mark it **caught** if an early hand restored the reference word. Mark it **kept** if no early hand changed it.
4. Score both words in the same sentence with a trigram model. It is trained on the Septuagint, the Apostolic Fathers and the New Testament without the book being scored. *Gain* is how many bits more probable the error is than the reference word.
5. Compare kept and caught errors inside each manuscript.

The main sample has 1,853 slips that changed one letter and made another real word. Of these 284 were caught and 1,569 were kept. Codex Bezae is left out of the main sample because its unique readings are often a different version of the text.

## Results

| Question | Result | 95% interval |
| --- | --- | --- |
| Gain of kept minus caught errors | +0.66 bits, p = 0.23 | −0.58 to +1.81 |
| Same comparison, each error replaced by other words one letter away (placebo) | +0.69 bits | −0.51 to +1.83 |
| Harder reading is the reference word, caught slips | 31% | 26% to 36% |
| Harder reading is the reference word, kept slips | 34% | 32% to 37% |
| Rank of kept slips among all real words one letter away, 0.5 if blind | 0.78 | 0.76 to 0.80 |

**No clear filter.** The interval includes zero. The placebo gives the same difference, so even the small gap says more about where errors occur than about the errors themselves. A gap of up to about 1.8 bits remains possible.

**The rule fails on slips.** Picking the harder reading would choose the slip about two times in three. For caught slips the direction is visible on the page, because an early hand restored the word.

**Slips still lean toward easy words.** A slip ranks above 78% of the other real words it could have become by changing one letter. Most of this comes from the words themselves. Put the same slip in another sentence and it still ranks at 0.75. Its own sentence adds 0.03 (0.02 to 0.04).

These two results fit together. The reference text is already made of words that suit their place. A slip can lean toward easy words and still land on a worse one.

## Checks

- **Nonsense is caught more often.** E. C. Colwell reported that nine in ten nonsense readings in P66 were corrected, against two in three of all its singular readings ([quoted by R. B. Waltz](https://www.skypoint.com/members/waltzmn/Correctors.html)). In our P66 list 80% of nonwords and 61% of real words were caught. Our nonwords are defined by a word list, so the figures are comparable in direction only.
- **Scribes omit more than they add.** J. R. Royse found this for P45, P46, P47, P66, P72 and P75 ([quoted by A. Farnes, 2018](https://etheses.bham.ac.uk/id/eprint/8285/1/Farnes18PhD.pdf)). Our word counts agree in all six, for example 63 omitted and 5 added in P45. Codex Bezae goes the other way with 2,981 and 3,784, as its longer text would suggest.
- **Wrong sentence placebo.** With each error placed in another error's sentence, the context part of the gap is −0.16 (−0.45 to +0.11).
- **Other choices.** The gap stays between +0.2 and +0.9 bits and its interval includes zero when we train without the New Testament, hold out Matthew, Mark and Luke together, drop damaged letters, compare inside each manuscript and book, use words of three letters or more, or level spelling more strictly. Leaving out any one of the nine manuscripts with the most caught slips gives +0.1 to +0.9. Adding Bezae gives +1.07 (−0.03 to +2.14).
- **One check disagrees.** With errors of every size the gap is +1.77 bits (+0.86 to +2.68). Larger differences include readings inherited from an older copy and deliberate edits. A scribe had no reason to correct those, so this cannot separate a filter from a mixture of kinds of reading.
- **Manuscripts differ.** P66 alone gives +5.5 bits (+2.8 to +8.2) from 75 slips. P47 gives +6.8 (+1.6 to +15.8) from only 20. The intervals of the other seven include zero. We looked at nine manuscripts, so the P66 result is a lead to test elsewhere.

All figures are in [results.json](../research/scribal-errors/results.json). Every error, with its place and scores, is in [events.tsv](../research/scribal-errors/events.tsv).

## Changes after seeing results

- **A bug.** The first run treated δι, a common spelling of δει, as the short form of δια. It also missed αλ as a spelling of αλλ. Together these created 31 false errors in the main sample, all of them kept. The fix moved the main gap from +0.58 to +0.66 bits. The interval included zero both times.
- **Added checks.** The rank in another sentence, the split of the harder-reading rule by number of letters, and a run without common spelling habits were added later. They are labelled in the results file. Without the spelling habits the gap is +0.95 (−0.34 to +2.11). The rule is right for 42% of two-letter changes and 48% to 52% of larger ones.
- **Counts.** The plan listed 281 caught and 1,579 kept. Those counts used a word list without the Apostolic Fathers.

## Limits

- **The rule was never meant for obvious slips.** One modern wording excludes cases where "a mechanical copying error would explain the roughness" (D. Ostrowski, [quoted here](https://en.wikipedia.org/wiki/Lectio_difficilior_potior)). Critics apply it to readings that spread and that make sense. Our sample is readings found in one early manuscript. The result measures why that exception matters. It does not refute the rule for shared variants.
- **Harder means less probable to a small model.** A trigram model sees two words on each side. It knows nothing about doctrine, style or story.
- **A kept error may be inherited.** A unique reading can come from a lost older copy.
- **Caught means caught early.** CNTR leaves out corrections made after about 400 AD. Its [technical reference](https://greekcntr.org/resources/technical.pdf) also says that a scribe's own corrections were often drawn from a second manuscript.
- **Few scribes.** Nine manuscripts supply nearly all caught slips.
- No specialist in Greek palaeography has reviewed this.

## Earlier work

[Cisne, Ziomkowski and Schwager (2010)](https://pmc.ncbi.nlm.nih.gov/articles/PMC2800184/) tested the rule with word frequency in two manuscripts of Lucretius. The rarer word was favoured by 0.257 bits. They used readings accepted by editors. In our slips the error is the rarer word on average, by 0.77 bits when caught and 0.29 when kept. The samples answer different questions. Theirs are plausible pairs settled by editors, and ours are unique slips. [Logion](https://aclanthology.org/2023.alp-1.20/) finds likely errors in Greek texts with a language model. [Landefeld (2022)](https://www.cambridge.org/core/journals/new-testament-studies/article/significance-of-corrections-for-the-examination-of-the-emergence-of-variants/E36B70EDC2B1D9AEEE50102D9FC76406) studies all corrections in four later manuscripts of Acts to explain how variants arose. We did not find an earlier test comparing the predictability of caught and kept errors. The search was brief.

## Reproduce

~~~sh
python3 tests/scribal_errors.py             # offline checks
python3 scripts/scribal_errors.py report    # every number from the stored table, offline
python3 scripts/scribal_errors.py fetch     # pinned sources, about 12 MB, into raw/
python3 scripts/scribal_errors.py score     # rebuild the table
~~~

No packages are needed.

## Credits and terms

- CNTR transcriptions, © 2020–2026 Alan Bunning, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/), commit `97ed235`.
- [Swete's Septuagint](https://github.com/nathans/lxx-swete), from Open Greek and Latin's First1KGreek, CC BY-SA 4.0, commit `26bad3e`.
- [Open Apostolic Fathers](https://github.com/jtauber/apostolic-fathers), James Tauber and Seumas Macdonald, CC BY-SA 4.0, commit `a07f920`.

The tables in [research/scribal-errors](../research/scribal-errors/) are adapted from the CNTR transcriptions and are shared under CC BY-SA 4.0. CNTR does not endorse this analysis.
