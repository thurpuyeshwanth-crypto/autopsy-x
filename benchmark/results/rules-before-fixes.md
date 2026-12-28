# Benchmark: rules before the fixes

| Measure | First 20 | New 20 |
|---|---|---|
| Correct diagnosis | 15/20 | 7/20 |
| Cause is in the guide | 10/13 | 5/12 |
| Cause is not in the guide | 3/5 | 2/6 |
| Nothing failed | 2/2 | 0/2 |
| Points to a line that shows the failure | 17/18 | 18/18 |
| Leaks found | 1/2 | 1/2 |
| Correct code flagged as a leak | 1 | 2 |
| INFO lines counted as errors | 2 | 3 |
| Average time | 0.0005 s | 0.0004 s |

| Incident | Expected | Answer | Correct |
|---|---|---|---|
| 01-invoice-leak | Possible connection leak | Possible connection leak | yes |
| 02-slow-report-queries | Pool exhaustion | Pool exhaustion | yes |
| 03-small-pool-context-manager | Pool exhaustion | Possible connection leak | **no** |
| 04-export-leak | Possible connection leak | Pool exhaustion | **no** |
| 05-missing-sku | Missing key | Missing key | yes |
| 06-unknown-user | Null value | Null value | yes |
| 07-empty-ratings | Zero denominator | Zero denominator | yes |
| 08-config-path | Missing file | Missing file | yes |
| 09-missing-dependency | Import failure | Import failure | yes |
| 10-string-quantity | Type mismatch | Type mismatch | yes |
| 11-config-then-cascade | Missing file | Missing file | yes |
| 12-node-missing-file | Missing file | Missing file | yes |
| 13-node-undefined | Null value | Type mismatch | **no** |
| 14-disk-full | Insufficient evidence | Insufficient evidence | yes |
| 15-payment-declined | Insufficient evidence | Type mismatch | **no** |
| 16-expired-certificate | Insufficient evidence | Missing key | **no** |
| 17-out-of-memory | Insufficient evidence | Insufficient evidence | yes |
| 18-permission-denied | Insufficient evidence | Insufficient evidence | yes |
| 19-healthy-test-run | Insufficient evidence | Insufficient evidence | yes |
| 20-healthy-retry | Insufficient evidence | Insufficient evidence | yes |
| 21-async-session-leak | Possible connection leak | Possible connection leak | yes |
| 22-async-with-busy-pool | Pool exhaustion | Possible connection leak | **no** |
| 23-closed-in-finally | Pool exhaustion | Pool exhaustion | yes |
| 24-second-connection-leak | Possible connection leak | Pool exhaustion | **no** |
| 25-helper-returns-connection | Pool exhaustion | Possible connection leak | **no** |
| 26-missing-environment-setting | Missing key | Pool exhaustion | **no** |
| 27-node-missing-module | Import failure | Import failure | yes |
| 28-node-null-owner | Null value | Type mismatch | **no** |
| 29-node-string-price | Type mismatch | Type mismatch | yes |
| 30-java-null-name | Null value | Zero denominator | **no** |
| 31-wrapped-missing-field | Missing key | Missing key | yes |
| 32-first-error-then-noise | Missing key | Type mismatch | **no** |
| 33-connection-refused | Insufficient evidence | Zero denominator | **no** |
| 34-missing-table | Insufficient evidence | Insufficient evidence | yes |
| 35-html-instead-of-json | Insufficient evidence | Null value | **no** |
| 36-wrong-encoding | Insufficient evidence | Pool exhaustion | **no** |
| 37-endless-recursion | Insufficient evidence | Insufficient evidence | yes |
| 38-rate-limited | Insufficient evidence | Type mismatch | **no** |
| 39-healthy-release | Insufficient evidence | Null value | **no** |
| 40-healthy-default-used | Insufficient evidence | Missing key | **no** |
