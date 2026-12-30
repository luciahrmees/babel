# Plan, written before scoring

Written 30 December 2026. At this point the errors had been extracted and counted. No language model had been trained and no error had been scored for predictability. The commit that adds this file comes before the commit that adds the scores.

## Question

A scribe copies a word wrongly. Sometimes the scribe notices and fixes it. Sometimes nobody does, and the error is passed on. Do the errors that escape correction fit their sentence better than the errors that get caught?

Textual critics often prefer the harder reading (*lectio difficilior*), because copyists are thought to drift toward the easier word. There are two ways that drift could arise. Scribes may slip toward easier words. Or scribes may slip in every direction and catch the slips that sound wrong. The second is a filter, like counting damage only on the aircraft that returned. A manuscript that preserves both a slip and its correction shows some of what the filter removed.

## Data

- Early Greek New Testament manuscripts, to about 400 AD, from the Center for New Testament Restoration (CNTR). The transcriptions mark what the scribe first wrote and what the scribe or an early corrector changed it to.
- An error is a word where one manuscript, as first written, disagrees with the CNTR reference text, no other CNTR witness or printed edition in the archive (WH, RP, ST, KJTR) shares its word, and at least two other witnesses support the reference. Words with missing or supplied letters are left out. Sacred names written as abbreviations are left out.
- Spelling is levelled first: ει/ι, αι/ε, double letters, movable nu, elision and iota adscript. What remains is a different word or a different form.
- **Caught** means the scribe or an early corrector restored the reference word. **Kept** means every early hand left the error. An error changed to some third word is dropped.

## Main test

- Sample: errors that are real Greek words, one letter away from the reference word, in every manuscript except Codex Bezae. A real word is a form found at least twice in the training texts. Bezae is left out because its unique readings are often a different version of the text and not slips.
- Score: *gain* = log2 P(sentence with the error) − log2 P(sentence with the reference word). P comes from a trigram model with Witten–Bell smoothing, trained on Swete's Septuagint, the Apostolic Fathers and the New Testament without the book being scored. Positive gain means the error is the easier reading.
- Statistic: mean gain of kept errors minus mean gain of caught errors, computed inside each manuscript and averaged with weights n₁n₀/(n₁+n₀).
- Uncertainty: 95% interval from resampling whole chapters of each manuscript. P value from shuffling caught/kept labels inside each manuscript, 10,000 times, two-sided.
- Prediction: the difference is above zero.

## What would change my mind

- An interval that includes zero means this sample does not show a filter.
- A difference below zero means scribes caught the errors that fitted best, which would count against the idea.
- A difference that also appears when each error is replaced by other real words one letter away would mean the result is about the place in the text and not about the error.

## Secondary questions

1. How often does the harder-reading rule pick the reference word? The rule is right when gain is above zero. Compare caught and kept errors with 50%.
2. Do slips lean toward the context at all? Rank each error among all real words one letter away from the reference word in the same place. A hand slipping blindly would average 0.5.
3. Is the difference carried by plain word frequency or by context? Split gain into log2 of the ratio of word frequencies and the remainder.

## Controls and placebos

- Known result 1: scribes catch nonsense more often than real words. E. C. Colwell reported this for P66.
- Known result 2: the scribes of P45, P46, P47, P66, P72 and P75 omit more than they add. J. R. Royse reported this from singular readings.
- Placebo A: replace each error with the average real word one letter away. The difference should vanish.
- Placebo B: score each error in the sentence of another error from the same manuscript. The context part of the difference should vanish.

## Robustness checks

All error sizes. Training without any New Testament text. Holding out Matthew, Mark and Luke together. Dropping words with damaged letters. Comparing inside each manuscript and book. Words of three letters or more. A stricter levelling that also merges ο/ω and η/ι/υ/οι. Adding Bezae. Leaving out each manuscript in turn.

## Known before scoring

Counts were seen. In the main sample 281 errors were caught and 1,579 were kept. One-letter nonwords were caught 295 times and kept 1,067 times, so the first known result was already visible in the pooled counts. A random sample of 50 errors was read to check the extraction.
