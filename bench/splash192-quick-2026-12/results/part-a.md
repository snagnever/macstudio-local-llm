VERDICT: PASS. Splash version of the Flash-Next slots in part C: 1.9.2

| Rule | Result | 1.8.2 -> 1.9.2 |
|---|---|---|
| Validity | PASS | no error, all keys right, cache hit 0.90 or more |
| Memory | PASS | wired peak 78.5 -> 77.87 GB, swap growth up to 0.0 GB |
| Turn at 128K, at most 1.05 | PASS | 5.789 -> 5.472, 0.945 (95% 0.897 to 0.986, likely real) |
| Decode at 128K, at least 0.95 | PASS | 119.7 -> 121.2, 1.013 (95% 0.965 to 1.087, within noise) |
| Prefill at 128K, at most 1.05 | PASS | 158.1 -> 132.9, 0.840 (95% 0.839 to 0.842, likely real) |
| Two sessions, at most 1.10 | PASS | 1.8.2: reader 2047 ms, longest pause of the writer 919 ms, 8 rounds; 1.9.2 gap 500: reader 2066 ms, longest pause of the writer 679 ms, 8 rounds; 1.9.2 gap 5000: reader 1279 ms, longest pause of the writer 1318 ms, 8 rounds. Passes with --decode-gap 500 |
| Tool calls | PASS | 20 of 20 sessions right, 0 turns with thinking only |

Check at 256K, one start per version, no decision: t_turno_s 5.861 -> 5.431 (0.93); warm_decode_tps 118.2 -> 123.6 (1.05); cold_ttft_s 332.7 -> 276.9 (0.83)
