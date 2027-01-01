# Comparison

OUTCOME: propose for the slot

Best configuration: pack GSQ-RCO IQ3_XXS (`gsq`)

## Iterations

| | Candidate | Against | Writing speed, 8 texts at 128K (95% interval) | Turn at 128K | Tokens per cycle | ms per cycle | Result |
|---|---|---|---|---:|---:|---:|---|
| 1 | pack GSQ-RCO IQ3_XXS | base configuration | 1.105 (1.043 to 1.176) | 0.851 | 2.48 → 2.22 | 28.9 → 22.7 | new best |
| 2 | draft v13, pack GSQ-RCO IQ3_XXS | pack GSQ-RCO IQ3_XXS | 1.014 (0.976 to 1.056) | 1.009 | 2.23 → 2.23 | 22.9 → 22.9 | no gain |
| 3 | draft v12, pack GSQ-RCO IQ3_XXS | pack GSQ-RCO IQ3_XXS | 0.974 (0.934 to 1.009) | 1.006 | 2.24 → 2.23 | 22.6 → 23.2 | no gain |
| 4 | pack GSQ-RCO IQ3_XXS, KV cache in BF16 | pack GSQ-RCO IQ3_XXS | 1.003 (0.976 to 1.029) | 1.045 | 2.21 → 2.26 | 22.6 → 22.9 | no gain |

## Confirmation, new starts

| Context | Measure | Base configuration | pack GSQ-RCO IQ3_XXS | Ratio (95% interval) | Reading |
|---|---|---:|---:|---|---|
| 128K | Agent turn (`T_turno`) | 5.836 s | 5.16 s | 0.890 (0.833 to 0.950) | likely real |
| 128K | Warm decode in the turn | 108.3 tok/s | 126.4 tok/s | 1.155 (1.060 to 1.259) | likely real |
| 128K | Cold first token | 107.6 s | 107.8 s | 1.002 (1.001 to 1.002) | likely real |
| 32K | Agent turn (`T_turno`) | 5.52 s | 4.853 s | 0.877 (0.837 to 0.918) | likely real |
| 32K | Warm decode in the turn | 112.6 tok/s | 131.8 tok/s | 1.175 (1.111 to 1.244) | likely real |
| 32K | Cold first token | 22.29 s | 22.33 s | 1.002 (1.001 to 1.002) | likely real |

## Writing speed by type of text, 128K

Ratio 1.133 (1.102 to 1.165), likely real

| Text | Base configuration | pack GSQ-RCO IQ3_XXS | Ratio |
|---|---:|---:|---:|
| analysis | 71.8 tok/s | 86.8 tok/s | 1.21 |
| code-python | 87.2 tok/s | 103.3 tok/s | 1.18 |
| code-sql | 101.2 tok/s | 112.3 tok/s | 1.11 |
| code-swift | 87.6 tok/s | 96.3 tok/s | 1.10 |
| log-summary | 89.1 tok/s | 100.1 tok/s | 1.12 |
| prose-en | 82.0 tok/s | 86.2 tok/s | 1.05 |
| prose-pt | 75.4 tok/s | 87.0 tok/s | 1.15 |
| refactor | 81.2 tok/s | 92.5 tok/s | 1.14 |

## Writing speed by type of text, 32K

Ratio 1.158 (1.137 to 1.177), likely real

| Text | Base configuration | pack GSQ-RCO IQ3_XXS | Ratio |
|---|---:|---:|---:|
| analysis | 77.4 tok/s | 92.1 tok/s | 1.19 |
| code-python | 94.6 tok/s | 108.6 tok/s | 1.15 |
| code-sql | 105.1 tok/s | 121.0 tok/s | 1.15 |
| code-swift | 85.9 tok/s | 102.9 tok/s | 1.20 |
| log-summary | 95.5 tok/s | 105.4 tok/s | 1.10 |
| prose-en | 79.7 tok/s | 90.5 tok/s | 1.14 |
| prose-pt | 81.7 tok/s | 94.1 tok/s | 1.15 |
| refactor | 82.4 tok/s | 97.9 tok/s | 1.19 |

## NemoChonk-Nano against Flash-Next Swift 1.5

| Context | Measure | Flash-Next Swift 1.5, Splash 1.9.2, effort xhigh (recorded) | NemoChonk-Nano base, pack GSQ-RCO IQ3_XXS, effort high | Ratio (95% interval) | Reading |
|---|---|---:|---:|---|---|
| 128K | Agent turn (`T_turno`) | 5.472 s | 5.16 s | 0.961 (0.902 to 1.024) | within noise |
| 128K | Warm decode in the turn | 121.2 tok/s | 126.4 tok/s | 1.017 (0.939 to 1.102) | within noise |
| 128K | Cold first token | 132.9 s | 107.8 s | 0.811 (0.810 to 0.813) | likely real |
| 32K | Agent turn (`T_turno`) | 5.333 s | 4.853 s | 0.915 (0.877 to 0.955) | likely real |
| 32K | Warm decode in the turn | 124 tok/s | 131.8 tok/s | 1.057 (1.002 to 1.114) | likely real |
| 32K | Cold first token | 27.99 s | 22.33 s | 0.798 (0.797 to 0.798) | likely real |
