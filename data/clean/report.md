# Dataset validation report

Input records: 1100  
Kept: 1042 (train 1042, dev 0)  
Rejected: 58  
AutoScientist rows (one per assistant turn): 1042

### Kept by type

| value | count | share |
|---|---|---|
| consumer_turn1 | 499 | 48% |
| fraud_turn1 | 349 | 33% |
| complete_facts | 84 | 8% |
| out_of_scope | 74 | 7% |
| adversarial | 36 | 3% |

### Kept by domain

| value | count | share |
|---|---|---|
| consumer | 499 | 48% |
| fraud | 349 | 33% |
| mixed | 84 | 8% |
| out_of_scope | 74 | 7% |
| adversarial | 36 | 3% |

### Kept by language

| value | count | share |
|---|---|---|
| en | 1042 | 100% |

### Kept by source file (which Adaption tool)

| value | count | share |
|---|---|---|
| A1_full.jsonl | 499 | 48% |
| B1_full.jsonl | 349 | 33% |
| C_full.jsonl | 84 | 8% |
| D_full.jsonl | 74 | 7% |
| E_full.jsonl | 36 | 3% |

### Rejection reasons

| value | count | share |
|---|---|---|
| unattributed | 36 | 58% |
| invented | 22 | 35% |
| guarantee | 2 | 3% |
| turn1_case_law | 1 | 2% |
| repealed_as_current | 1 | 2% |
