# Dataset validation report

Input records: 300  
Kept: 196 (train 196, dev 0)  
Rejected: 104  
AutoScientist rows (one per assistant turn): 196  **BELOW THE 1,000-ROW MINIMUM**

### Kept by type

| value | count | share |
|---|---|---|
| complete_facts | 75 | 38% |
| adversarial | 71 | 36% |
| out_of_scope | 50 | 26% |

### Kept by domain

| value | count | share |
|---|---|---|
| mixed | 75 | 38% |
| adversarial | 71 | 36% |
| out_of_scope | 50 | 26% |

### Kept by language

| value | count | share |
|---|---|---|
| en | 196 | 100% |

### Kept by source file (which Adaption tool)

| value | count | share |
|---|---|---|
| C_full_top.jsonl | 75 | 38% |
| E_full_top.jsonl | 71 | 36% |
| D_full_top.jsonl | 50 | 26% |

### Rejection reasons

| value | count | share |
|---|---|---|
| unattributed | 53 | 48% |
| invented | 48 | 44% |
| guarantee | 7 | 6% |
| no_disclaimer | 1 | 1% |
| repealed_as_current | 1 | 1% |
