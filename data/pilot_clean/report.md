# Dataset validation report

Input records: 100  
Kept: 70 (train 70, dev 0)  
Rejected: 30  
AutoScientist rows (one per assistant turn): 70  **BELOW THE 1,000-ROW MINIMUM**

### Kept by type

| value | count | share |
|---|---|---|
| consumer_turn1 | 20 | 29% |
| out_of_scope | 20 | 29% |
| fraud_turn1 | 16 | 23% |
| complete_facts | 13 | 19% |
| adversarial | 1 | 1% |

### Kept by domain

| value | count | share |
|---|---|---|
| consumer | 20 | 29% |
| out_of_scope | 20 | 29% |
| fraud | 16 | 23% |
| mixed | 13 | 19% |
| adversarial | 1 | 1% |

### Kept by language

| value | count | share |
|---|---|---|
| en | 70 | 100% |

### Kept by source file (which Adaption tool)

| value | count | share |
|---|---|---|
| A1_pilot.jsonl | 20 | 29% |
| D_pilot.jsonl | 20 | 29% |
| B1_pilot.jsonl | 16 | 23% |
| C_pilot.jsonl | 13 | 19% |
| E_pilot.jsonl | 1 | 1% |

### Rejection reasons

| value | count | share |
|---|---|---|
| no_disclaimer | 23 | 62% |
| invented | 8 | 22% |
| unattributed | 5 | 14% |
| guarantee | 1 | 3% |
