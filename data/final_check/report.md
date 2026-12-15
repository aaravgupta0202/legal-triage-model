# Dataset validation report

Input records: 849  
Kept: 825 (train 825, dev 0)  
Rejected: 24  
AutoScientist rows (one per assistant turn): 1650

### Kept by type

| value | count | share |
|---|---|---|
| multi_turn_final | 825 | 100% |

### Kept by domain

| value | count | share |
|---|---|---|
| consumer | 485 | 59% |
| fraud | 340 | 41% |

### Kept by language

| value | count | share |
|---|---|---|
| en | 825 | 100% |

### Kept by source file (which Adaption tool)

| value | count | share |
|---|---|---|
| final_answers.jsonl | 825 | 100% |

### Rejection reasons

| value | count | share |
|---|---|---|
| unattributed | 14 | 52% |
| no_disclaimer | 7 | 26% |
| invented | 6 | 22% |
