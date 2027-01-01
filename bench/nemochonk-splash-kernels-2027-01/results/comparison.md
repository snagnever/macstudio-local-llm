# Comparison

OUTCOME: keep the release

Base: 98.5 tok/s. The released 1.9.3 has 98.0 in the record: the same within 2%.

| Engine | Writing speed | Ratio | 95% between texts | 95% between starts | Result |
|---|---:|---:|---|---|---|
| fewer verified rows (PR 1465) (`floor`) | 98.3 tok/s | 0.999 | 0.984 to 1.016 | 0.964 to 1.035 | no gain |

| Engine | Starts, tok/s | Tokens per cycle | ms per cycle |
|---|---|---|---|
| Splash 1.9.3, no change | 98.0 / 99.7 / 97.6 | 2.22 / 2.30 / 2.22 | 22.55 / 22.97 / 22.63 |
| fewer verified rows (PR 1465) | 97.5 / 100.1 / 97.4 | 2.45 / 2.50 / 2.44 | 25.02 / 24.87 / 25.07 |
