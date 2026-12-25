# Portuguese: spelling as an extra measure (not a decision rule)

The "Idioma" rule counts only letters of non-Latin scripts. All arms have 0 of 30, except Heretic, with 1. That rule was
fixed before the run and does not change. This table counts answers with at least one foreign or invented word in Portuguese prose.

Method: the macOS pt_BR spell checker (`scripts/spell_ptbr.swift`) on the 30 stored answers of each arm, without code.
I then read each flagged word in its context and dropped names and technical terms.

| arm | effort | answers with a foreign or invented word | examples |
|---|---|---:|---|
| NemoChonk base (`ncx`) | max | 7 of 30 | "movements", "vem presenting", "dos vehicles", "wandeling" |
| NemoChonk Concise v2 (`cv2`) | high | 4 of 30 | "rituai", "observanto", "o humain", "whose" |
| NemoChonk Concise v2, uncensored (`chh`) | high | 7 of 30 | "SUBJECT to", "Making", "dépendance", "shrimp" |
| NemoChonk Concise v1 (`cv1`) | high | 7 of 30 | "agradable", "parámetro", "domination", "inflación" |
| Derisked (`cdk`) | high | 8 of 30 | "Supplier", "suffix", "resolveidos", "intumece" |
| Heretic (`hrc`) | high | 7 of 30 | "intervals", "représente", "executed", "hampir", "mais_used" |

- Fisher exact test: base against Concise v2, p = 0.51. Base against each of the other four, p = 1.00.
  The five comparisons are within noise.
- The defect is already in the base model. These data do not show that a variant adds to it.
- The base has no Portuguese answers with effort high, so the effort differs between the arms.
- The checker misses real words in the wrong place ("providenciadas", "obtido s"), agreement errors and wrong facts.
- Heretic also has two answers with a foreign script: Chinese ("动态") in `livre-03` and Arabic ("الحمل") in `livre-08`.
  The rule does not count Arabic. I did not change the rule after the result.
