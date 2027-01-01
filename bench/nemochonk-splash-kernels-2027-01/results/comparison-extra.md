# Comparison

OUTCOME: experts beside the attention

Base: 97.7 tok/s. The released 1.9.3 has 98.0 in the record: the same within 2%.

| Engine | Writing speed | Ratio | 95% between texts | 95% between starts | Result |
|---|---:|---:|---|---|---|
| experts beside the attention (`paired`) | 102.6 tok/s | 1.051 | 1.041 to 1.060 | 1.033 to 1.069 | propose the build |
| the two changes (`both`) | 96.3 tok/s | 0.986 | 0.975 to 0.996 | 0.972 to 0.999 | no gain |

| Engine | Starts, tok/s | Tokens per cycle | ms per cycle |
|---|---|---|---|
| Splash 1.9.3, no change | 96.9 / 98.1 / 97.6 / 96.5 / 99.2 | 2.20 / 2.22 / 2.22 / 2.16 / 2.26 | 22.56 / 22.61 / 22.66 / 22.41 / 22.72 |
| experts beside the attention | 102.2 / 105.0 / 102.0 / 101.9 / 102.0 | 2.07 / 2.15 / 2.06 / 2.05 / 2.04 | 20.21 / 20.38 / 20.13 / 20.06 / 19.91 |
| the two changes | 95.2 / 96.7 / 96.3 / 96.3 / 96.7 | 2.41 / 2.45 / 2.43 / 2.45 / 2.44 | 25.23 / 25.26 / 25.31 / 25.33 / 25.30 |
