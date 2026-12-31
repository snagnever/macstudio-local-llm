# Comparison

OUTCOME: test the quality


## Splash against oMLX, effort high on both

| Context | Measure | NemoChonk base, oMLX 0.8.9 | NemoChonk base, Splash 1.9.3 | Ratio (95% interval) | Reading |
|---|---|---:|---:|---|---|
| 32K | `T_turno` | 6.557 s | 5.601 s | 0.841 (0.772 to 0.915) | likely real |
| 32K | Warm decode | 96.93 tok/s | 110.6 tok/s | 1.164 (1.048 to 1.291) | likely real |
| 32K | Cold first token | 28.12 s | 22.29 s | 0.793 (0.792 to 0.793) | likely real |
| 128K | `T_turno` | 7.162 s | 5.918 s | 0.825 (0.811 to 0.840) | likely real |
| 128K | Warm decode | 91.99 tok/s | 106.5 tok/s | 1.160 (1.129 to 1.193) | likely real |
| 128K | Cold first token | 135.4 s | 107.7 s | 0.794 (0.787 to 0.800) | likely real |
| 256K | `T_turno` | 8.601 s | 5.936 s | 0.690 | noise not measured |
| 256K | Warm decode | 77.54 tok/s | 111.7 tok/s | 1.441 | noise not measured |
| 256K | Cold first token | 293.2 s | 233.7 s | 0.797 | noise not measured |

## NemoChonk against the driver, both on Splash

| Context | Measure | Flash-Next Swift 1.5, 1.9.2, effort xhigh | NemoChonk base, Splash 1.9.3, effort high | Ratio (95% interval) | Reading |
|---|---|---:|---:|---|---|
| 32K | `T_turno` | 5.333 s | 5.601 s | 1.030 (0.931 to 1.141) | within noise |
| 32K | Warm decode | 124 tok/s | 110.6 tok/s | 0.914 (0.807 to 1.034) | within noise |
| 32K | Cold first token | 27.99 s | 22.29 s | 0.796 (0.796 to 0.797) | likely real |
| 128K | `T_turno` | 5.472 s | 5.918 s | 1.096 (1.038 to 1.156) | likely real |
| 128K | Warm decode | 121.2 tok/s | 106.5 tok/s | 0.865 (0.808 to 0.927) | likely real |
| 128K | Cold first token | 132.9 s | 107.7 s | 0.810 (0.808 to 0.812) | likely real |
| 256K | `T_turno` | 5.431 s | 5.936 s | 1.093 | noise not measured |
| 256K | Warm decode | 123.6 tok/s | 111.7 tok/s | 0.904 | noise not measured |
| 256K | Cold first token | 276.9 s | 233.7 s | 0.844 | noise not measured |

## Decode by type of text, 32K

Ratio 1.015 (0.964 to 1.081), within noise

| Text | NemoChonk base, oMLX 0.8.9 | NemoChonk base, Splash 1.9.3 | Ratio |
|---|---:|---:|---:|
| analysis | 81.3 tok/s | 76.6 tok/s | 0.94 |
| code-python | 87.0 tok/s | 90.0 tok/s | 1.03 |
| code-sql | 87.7 tok/s | 106.4 tok/s | 1.21 |
| code-swift | 85.9 tok/s | 85.2 tok/s | 0.99 |
| log-summary | 89.6 tok/s | 97.5 tok/s | 1.09 |
| prose-en | 83.2 tok/s | 76.8 tok/s | 0.92 |
| prose-pt | 78.4 tok/s | 76.5 tok/s | 0.98 |
| refactor | 85.2 tok/s | 83.4 tok/s | 0.98 |

## Decode by type of text, 128K

Ratio 1.041 (0.991 to 1.096), within noise

| Text | NemoChonk base, oMLX 0.8.9 | NemoChonk base, Splash 1.9.3 | Ratio |
|---|---:|---:|---:|
| analysis | 77.2 tok/s | 70.9 tok/s | 0.92 |
| code-python | 82.6 tok/s | 87.4 tok/s | 1.06 |
| code-sql | 86.9 tok/s | 104.3 tok/s | 1.20 |
| code-swift | 83.1 tok/s | 84.5 tok/s | 1.02 |
| log-summary | 83.1 tok/s | 90.2 tok/s | 1.09 |
| prose-en | 74.8 tok/s | 79.8 tok/s | 1.07 |
| prose-pt | 74.4 tok/s | 75.7 tok/s | 1.02 |
| refactor | 79.6 tok/s | 78.5 tok/s | 0.99 |

## Memory

| Engine | Peak wired memory | Swap growth |
|---|---:|---:|
| omlx | 67.06 GB | 0.0 GB |
| splash | 59.89 GB | 0.0 GB |
