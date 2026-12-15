# Dataset validation report

Input records: 888  
Kept: 883 (train 883, dev 0)  
Rejected: 5  
AutoScientist rows (one per assistant turn): 884  **BELOW THE 1,000-ROW MINIMUM**

### Kept by type

| value | count | share |
|---|---|---|
| consumer_turn1 | 499 | 57% |
| fraud_turn1 | 349 | 40% |
| multi_turn_final | 35 | 4% |

### Kept by domain

| value | count | share |
|---|---|---|
| consumer | 520 | 59% |
| fraud | 363 | 41% |

### Kept by language

| value | count | share |
|---|---|---|
| en | 883 | 100% |

### Kept by source file (which Adaption tool)

| value | count | share |
|---|---|---|
| A1_full.jsonl | 499 | 57% |
| B1_full.jsonl | 349 | 40% |
| final_answers.jsonl | 35 | 4% |

### Rejection reasons

| value | count | share |
|---|---|---|
| unattributed | 3 | 50% |
| invented | 1 | 17% |
| no_disclaimer | 1 | 17% |
| turn1_case_law | 1 | 17% |
