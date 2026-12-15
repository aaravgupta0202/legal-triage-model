# Dataset validation report

Input records: 452  
Kept: 448 (train 448, dev 0)  
Rejected: 4  
AutoScientist rows (one per assistant turn): 448  **BELOW THE 1,000-ROW MINIMUM**

### Kept by type

| value | count | share |
|---|---|---|
| fraud_turn1 | 226 | 50% |
| multi_turn_final | 222 | 50% |

### Kept by domain

| value | count | share |
|---|---|---|
| fraud | 448 | 100% |

### Kept by language

| value | count | share |
|---|---|---|
| en | 448 | 100% |

### Kept by source file (which Adaption tool)

| value | count | share |
|---|---|---|
| gen_fraud.jsonl | 448 | 100% |

### Rejection reasons

| value | count | share |
|---|---|---|
| unattributed | 3 | 50% |
| invented | 3 | 50% |
