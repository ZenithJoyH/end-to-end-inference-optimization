# A/B summary

rounds per scene = r1..r3 (median across rounds); baseline = baseline/ dir


## S1-prefill-heavy

| metric | baseline median | bn16 median | bn16 delta% |
|---|---|---|---|
| mean_ttft_ms | 8863.76 | 7417.36 | -16.32 |
| median_ttft_ms | 8079.40 | 4708.01 | -41.73 |
| p99_ttft_ms | 13401.70 | 17375.91 | +29.65 |
| mean_tpot_ms | 441.12 | 268.92 | -39.04 |
| median_tpot_ms | 486.27 | 323.89 | -33.39 |
| p99_tpot_ms | 761.42 | 401.79 | -47.23 |
| output_throughput | 1.3353 | 1.3156 | -1.48 |
| total_token_throughput | 1368.69 | 1348.44 | -1.48 |
| request_throughput | 0.1669 | 0.1644 | -1.48 |
| duration | 23.96 | 24.32 | +1.50 |

per-round detail:

  bn16:
    r1 ttft_mean=5127.47 ttft_med=4708.01 ttft_p99=8224.06 tpot_mean=231.93 tpot_med=251.46 tpot_p99=396.11 out_tok_s=2.3610 total_tok_s=2420.01 dur=13.55 completed=4 failed=0
    r2 ttft_mean=10247.70 ttft_med=10664.33 ttft_p99=17375.91 tpot_mean=268.92 tpot_med=323.89 tpot_p99=401.79 out_tok_s=1.3156 total_tok_s=1348.44 dur=24.32 completed=4 failed=0
    r3 ttft_mean=7417.36 ttft_med=4409.92 ttft_p99=18189.32 tpot_mean=834.67 tpot_med=400.56 tpot_p99=2448.28 out_tok_s=1.2037 total_tok_s=1233.82 dur=26.58 completed=4 failed=0

  baseline:
    r1 ttft_mean=8670.63 ttft_med=7874.24 ttft_p99=13054.79 tpot_mean=440.17 tpot_med=484.59 tpot_p99=761.03 out_tok_s=1.3585 total_tok_s=1392.47 dur=23.56 completed=4 failed=0
    r2 ttft_mean=8863.76 ttft_med=8079.40 ttft_p99=13401.70 tpot_mean=441.81 tpot_med=487.72 tpot_p99=761.42 out_tok_s=1.3353 total_tok_s=1368.69 dur=23.96 completed=4 failed=0
    r3 ttft_mean=9219.44 ttft_med=8431.46 ttft_p99=14127.53 tpot_mean=441.12 tpot_med=486.27 tpot_p99=761.46 out_tok_s=1.2973 total_tok_s=1329.75 dur=24.67 completed=4 failed=0

## S2-prefill-mid

| metric | baseline median | bn16 median | bn16 delta% |
|---|---|---|---|
| mean_ttft_ms | 16682.21 | 10259.36 | -38.50 |
| median_ttft_ms | 16831.75 | 10139.35 | -39.76 |
| p99_ttft_ms | 24010.86 | 14169.27 | -40.99 |
| mean_tpot_ms | 778.84 | 398.73 | -48.80 |
| median_tpot_ms | 977.52 | 506.98 | -48.14 |
| p99_tpot_ms | 1126.04 | 548.52 | -51.29 |
| output_throughput | 2.6282 | 4.4272 | +68.45 |
| total_token_throughput | 1348.26 | 2271.17 | +68.45 |
| request_throughput | 0.3285 | 0.5534 | +68.45 |
| duration | 24.35 | 14.46 | -40.64 |

per-round detail:

  bn16:
    r1 ttft_mean=10367.69 ttft_med=10433.18 ttft_p99=14169.27 tpot_mean=398.73 tpot_med=506.98 tpot_p99=548.26 out_tok_s=4.4272 total_tok_s=2271.17 dur=14.46 completed=8 failed=0
    r2 ttft_mean=10070.55 ttft_med=10139.35 ttft_p99=13869.77 tpot_mean=398.59 tpot_med=506.83 tpot_p99=548.52 out_tok_s=4.5208 total_tok_s=2319.19 dur=14.16 completed=8 failed=0
    r3 ttft_mean=10259.36 ttft_med=5497.47 ttft_p99=22119.09 tpot_mean=1319.46 tpot_med=1427.52 tpot_p99=2389.23 out_tok_s=2.8562 total_tok_s=1465.22 dur=22.41 completed=8 failed=0

  baseline:
    r1 ttft_mean=15610.56 ttft_med=15774.66 ttft_p99=22987.31 tpot_mean=783.15 tpot_med=986.23 tpot_p99=1129.07 out_tok_s=2.7434 total_tok_s=1407.38 dur=23.33 completed=8 failed=0
    r2 ttft_mean=16682.21 ttft_med=16831.75 ttft_p99=24010.86 tpot_mean=778.84 tpot_med=977.52 tpot_p99=1126.04 out_tok_s=2.6282 total_tok_s=1348.26 dur=24.35 completed=8 failed=0
    r3 ttft_mean=19087.11 ttft_med=19239.60 ttft_p99=26382.96 tpot_mean=775.20 tpot_med=973.24 tpot_p99=1120.49 out_tok_s=2.3950 total_tok_s=1228.65 dur=26.72 completed=8 failed=0

## S3-mixed

| metric | baseline median | bn16 median | bn16 delta% |
|---|---|---|---|
| mean_ttft_ms | 5341.13 | 1867.30 | -65.04 |
| median_ttft_ms | 5460.85 | 1884.42 | -65.49 |
| p99_ttft_ms | 6389.51 | 2882.28 | -54.89 |
| mean_tpot_ms | 44.87 | 44.74 | -0.28 |
| median_tpot_ms | 44.77 | 44.74 | -0.05 |
| p99_tpot_ms | 46.31 | 45.87 | -0.95 |
| output_throughput | 159.68 | 171.73 | +7.55 |
| total_token_throughput | 319.35 | 343.46 | +7.55 |
| request_throughput | 0.1559 | 0.1677 | +7.55 |
| duration | 51.30 | 47.70 | -7.02 |

per-round detail:

  bn16:
    r1 ttft_mean=1867.30 ttft_med=1884.42 ttft_p99=2882.28 tpot_mean=44.74 tpot_med=44.74 tpot_p99=45.87 out_tok_s=171.73 total_tok_s=343.46 dur=47.70 completed=8 failed=0
    r2 ttft_mean=1798.20 ttft_med=1865.22 ttft_p99=2643.07 tpot_mean=44.62 tpot_med=44.57 tpot_p99=45.68 out_tok_s=172.43 total_tok_s=344.86 dur=47.51 completed=8 failed=0
    r3 ttft_mean=14363.79 ttft_med=18619.31 ttft_p99=19403.43 tpot_mean=48.91 tpot_med=44.77 tpot_p99=62.26 out_tok_s=127.08 total_tok_s=254.15 dur=64.47 completed=8 failed=0

  baseline:
    r1 ttft_mean=9736.96 ttft_med=9829.89 ttft_p99=15585.35 tpot_mean=49.92 tpot_med=49.85 tpot_p99=55.15 out_tok_s=134.55 total_tok_s=269.11 dur=60.88 completed=8 failed=0
    r2 ttft_mean=5341.13 ttft_med=5460.85 ttft_p99=6389.51 tpot_mean=44.87 tpot_med=44.77 tpot_p99=46.31 out_tok_s=159.68 total_tok_s=319.35 dur=51.30 completed=8 failed=0
    r3 ttft_mean=4578.07 ttft_med=4695.97 ttft_p99=5624.84 tpot_mean=44.82 tpot_med=44.71 tpot_p99=46.25 out_tok_s=162.26 total_tok_s=324.52 dur=50.49 completed=8 failed=0
