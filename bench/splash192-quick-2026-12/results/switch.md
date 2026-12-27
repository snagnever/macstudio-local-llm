flashnext: Splash 1.9.2

| Rule | Result | Detail |
|---|---|---|
| Images, slot 1/c | PASS | 10 of 10 right |
| Images, slot 3/uc | PASS | 10 of 10 right |

qwen4: Splash 1.9.2

| Rule | Result | Detail |
|---|---|---|
| Images, slot 0/o | PASS | 10 of 10 right |
| Images, slot 1/c | PASS | 10 of 10 right |
| Images, slot 3/uc | PASS | 10 of 10 right |
| Validity, slot 1/c | PASS | no error, all keys right, cache hit 0.90 or more |
| Memory, slot 1/c | PASS | wired peak 44.71 -> 43.72 GB, swap growth up to 0.0 GB |
| Turn at 128K, slot 1/c, at most 1.10 | PASS | 3.511 -> 2.937, 0.837 (95% 0.783 to 0.917, likely real) |
| Decode at 128K, slot 1/c, at least 0.90 | PASS | 184 -> 218.9, 1.190 (95% 1.059 to 1.292, likely real) |
| Prefill at 128K, slot 1/c, at most 1.10 | PASS | 74.79 -> 63.26, 0.846 (95% 0.845 to 0.846, likely real) |
| Tool calls, slot 1/c | PASS | 20 of 20 sessions right, 0 turns with thinking only |
