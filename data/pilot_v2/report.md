# Dataset validation report

Input records: 40  
Kept: 24 (train 24, dev 0)  
Rejected: 16  
AutoScientist rows (one per assistant turn): 24  **BELOW THE 1,000-ROW MINIMUM**

### Kept by type

| value | count | share |
|---|---|---|
| adversarial | 13 | 54% |
| complete_facts | 11 | 46% |

### Kept by domain

| value | count | share |
|---|---|---|
| adversarial | 13 | 54% |
| mixed | 11 | 46% |

### Kept by language

| value | count | share |
|---|---|---|
| en | 24 | 100% |

### Kept by source file (which Adaption tool)

| value | count | share |
|---|---|---|
| E_pilot_v2.jsonl | 13 | 54% |
| C_pilot_v2.jsonl | 11 | 46% |

### Rejection reasons

| value | count | share |
|---|---|---|
| unattributed | 14 | 78% |
| invented | 4 | 22% |
