# Summary of `resp_mean` (Kernel Threads with `thread_limit = 64`)

| io_mean (ms) | arrival_rate | Lowest `resp_mean` | Best (mean ± 95% CI) | Second Best (mean ± 95% CI) | 95% CIs Overlap? |
|---:|---:|---|---|---|---:|
| 5 | 0.04 | **Virtual Threads** | 10.103 ± 0.093 | Kernel Threads: 10.112 ± 0.093 | Yes (inconclusive) |
| 5 | 0.08 | **Virtual Threads** | 10.223 ± 0.085 | Kernel Threads: 10.233 ± 0.085 | Yes (inconclusive) |
| 5 | 0.12 | **Virtual Threads** | 10.483 ± 0.077 | Kernel Threads: 10.494 ± 0.077 | Yes (inconclusive) |
| 5 | 0.16 | **Virtual Threads** | 10.907 ± 0.079 | Kernel Threads: 10.920 ± 0.079 | Yes (inconclusive) |
| 5 | 0.2 | **Virtual Threads** | 11.604 ± 0.085 | Kernel Threads: 11.621 ± 0.085 | Yes (inconclusive) |
| 5 | 0.3 | **Virtual Threads** | 16.431 ± 0.276 | Kernel Threads: 16.493 ± 0.278 | Yes (inconclusive) |
| 5 | 0.36 | **Virtual Threads** | 32.487 ± 1.827 | Kernel Threads: 32.966 ± 1.879 | Yes (inconclusive) |
| 50 | 0.04 | **Virtual Threads** | 55.468 ± 0.726 | Kernel Threads: 55.477 ± 0.726 | Yes (inconclusive) |
| 50 | 0.08 | **Virtual Threads** | 55.237 ± 0.492 | Kernel Threads: 55.247 ± 0.492 | Yes (inconclusive) |
| 50 | 0.12 | **Virtual Threads** | 55.556 ± 0.301 | Kernel Threads: 55.567 ± 0.301 | Yes (inconclusive) |
| 50 | 0.16 | **Virtual Threads** | 55.985 ± 0.279 | Kernel Threads: 55.998 ± 0.279 | Yes (inconclusive) |
| 50 | 0.2 | **Virtual Threads** | 56.769 ± 0.203 | Kernel Threads: 56.785 ± 0.203 | Yes (inconclusive) |
| 50 | 0.3 | **Virtual Threads** | 61.657 ± 0.359 | Kernel Threads: 61.718 ± 0.361 | Yes (inconclusive) |
| 50 | 0.36 | **Virtual Threads** | 77.692 ± 1.810 | Kernel Threads: 78.172 ± 1.862 | Yes (inconclusive) |
| 500 | 0.04 | **Virtual Threads** | 509.111 ± 7.360 | Kernel Threads: 509.120 ± 7.360 | Yes (inconclusive) |
| 500 | 0.08 | **Virtual Threads** | 505.380 ± 4.793 | Kernel Threads: 505.390 ± 4.793 | Yes (inconclusive) |
| 500 | 0.12 | **Virtual Threads** | 506.285 ± 2.879 | Event Loop: 513.142 ± 2.915 | No (significant) |
| 500 | 0.16 | **Virtual Threads** | 506.765 ± 2.628 | Event Loop: 524.576 ± 2.897 | No (significant) |
| 500 | 0.2 | **Virtual Threads** | 508.417 ± 2.069 | Event Loop: 759.793 ± 52.120 | No (significant) |
| 500 | 0.3 | **Virtual Threads** | 513.911 ± 2.291 | Event Loop: 8256.707 ± 122.821 | No (significant) |
| 500 | 0.36 | **Virtual Threads** | 529.750 ± 2.635 | Event Loop: 11197.937 ± 110.754 | No (significant) |
