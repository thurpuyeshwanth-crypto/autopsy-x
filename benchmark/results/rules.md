# Benchmark: rules

| Measure | First 20 | New 20 | Other languages 30 |
|---|---|---|---|
| Correct diagnosis | 20/20 | 19/20 | 30/30 |
| Cause is in the guide | 17/17 | 16/17 | 26/26 |
| Cause is not in the guide | 1/1 | 1/1 | 3/3 |
| Nothing failed | 2/2 | 2/2 | 1/1 |
| Points to a line that shows the failure | 18/18 | 18/18 | 28/29 |
| Finds the failing code line | not labelled | not labelled | 25/25 |
| Leaks found | 2/2 | 2/2 | 0/0 |
| Correct code flagged as a leak | 0 | 1 | 0 |
| INFO lines counted as errors | 0 | 0 | 0 |
| Average time | 0.0005 s | 0.0007 s | 0.0002 s |

| Incident | Expected | Answer | Correct |
|---|---|---|---|
| 01-invoice-leak | Possible connection leak | Possible connection leak | yes |
| 02-slow-report-queries | Pool exhaustion | Pool exhaustion | yes |
| 03-small-pool-context-manager | Pool exhaustion | Pool exhaustion | yes |
| 04-export-leak | Possible connection leak | Possible connection leak | yes |
| 05-missing-sku | Missing key | Missing key | yes |
| 06-unknown-user | Null value | Null value | yes |
| 07-empty-ratings | Zero denominator | Zero denominator | yes |
| 08-config-path | Missing file | Missing file | yes |
| 09-missing-dependency | Import failure | Import failure | yes |
| 10-string-quantity | Type mismatch | Type mismatch | yes |
| 11-config-then-cascade | Missing file | Missing file | yes |
| 12-node-missing-file | Missing file | Missing file | yes |
| 13-node-undefined | Null value | Null value | yes |
| 14-disk-full | Disk full | Disk full | yes |
| 15-payment-declined | Insufficient evidence | Insufficient evidence | yes |
| 16-expired-certificate | Untrusted certificate | Untrusted certificate | yes |
| 17-out-of-memory | Out of memory | Out of memory | yes |
| 18-permission-denied | Access denied | Access denied | yes |
| 19-healthy-test-run | Insufficient evidence | Insufficient evidence | yes |
| 20-healthy-retry | Insufficient evidence | Insufficient evidence | yes |
| 21-async-session-leak | Possible connection leak | Possible connection leak | yes |
| 22-async-with-busy-pool | Pool exhaustion | Pool exhaustion | yes |
| 23-closed-in-finally | Pool exhaustion | Pool exhaustion | yes |
| 24-second-connection-leak | Possible connection leak | Possible connection leak | yes |
| 25-helper-returns-connection | Pool exhaustion | Possible connection leak | **no** |
| 26-missing-environment-setting | Missing key | Missing key | yes |
| 27-node-missing-module | Import failure | Import failure | yes |
| 28-node-null-owner | Null value | Null value | yes |
| 29-node-string-price | Type mismatch | Type mismatch | yes |
| 30-java-null-name | Null value | Null value | yes |
| 31-wrapped-missing-field | Missing key | Missing key | yes |
| 32-first-error-then-noise | Missing key | Missing key | yes |
| 33-connection-refused | Connection refused | Connection refused | yes |
| 34-missing-table | Database schema mismatch | Database schema mismatch | yes |
| 35-html-instead-of-json | Invalid data | Invalid data | yes |
| 36-wrong-encoding | Invalid data | Invalid data | yes |
| 37-endless-recursion | Endless recursion | Endless recursion | yes |
| 38-rate-limited | Insufficient evidence | Insufficient evidence | yes |
| 39-healthy-release | Insufficient evidence | Insufficient evidence | yes |
| 40-healthy-default-used | Insufficient evidence | Insufficient evidence | yes |
| 41-go-nil-pointer | Null value | Null value | yes |
| 42-go-index | Index out of range | Index out of range | yes |
| 43-go-concurrent-map | Concurrent access | Concurrent access | yes |
| 44-rust-unwrap | Null value | Null value | yes |
| 45-rust-mismatched-types | Type mismatch | Type mismatch | yes |
| 46-c-buffer-overflow | Memory access fault | Memory access fault | yes |
| 47-c-segfault | Memory access fault | Memory access fault | yes |
| 48-cpp-out-of-range | Index out of range | Index out of range | yes |
| 49-java-array-index | Index out of range | Index out of range | yes |
| 50-java-class-cast | Type mismatch | Type mismatch | yes |
| 51-java-heap | Out of memory | Out of memory | yes |
| 52-kotlin-lateinit | Null value | Null value | yes |
| 53-csharp-null | Null value | Null value | yes |
| 54-csharp-missing-key | Missing key | Missing key | yes |
| 55-php-array-key | Missing key | Missing key | yes |
| 56-php-null-member | Null value | Null value | yes |
| 57-ruby-nil | Null value | Null value | yes |
| 58-ruby-zero | Zero denominator | Zero denominator | yes |
| 59-swift-index | Index out of range | Index out of range | yes |
| 60-dart-null-check | Null value | Null value | yes |
| 61-dart-range | Index out of range | Index out of range | yes |
| 62-perl-zero | Zero denominator | Zero denominator | yes |
| 63-node-recursion | Endless recursion | Endless recursion | yes |
| 64-node-syntax | Syntax or build error | Syntax or build error | yes |
| 65-typescript-build | Type mismatch | Type mismatch | yes |
| 66-sql-deadlock | Concurrent access | Concurrent access | yes |
| 67-bash-missing-program | Insufficient evidence | Insufficient evidence | yes |
| 68-elixir-clause | Insufficient evidence | Insufficient evidence | yes |
| 69-scala-match | Insufficient evidence | Insufficient evidence | yes |
| 70-go-healthy-tests | Insufficient evidence | Insufficient evidence | yes |
