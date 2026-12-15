# Dataset validation report

Input records: 2339  
Kept: 1300 (train 1300, dev 0)  
Rejected: 1039  
AutoScientist rows (one per assistant turn): 1300

### Kept by type

| value | count | share |
|---|---|---|
| multi_turn_final | 441 | 34% |
| consumer_turn1 | 377 | 29% |
| complete_facts | 125 | 10% |
| out_of_scope | 121 | 9% |
| adversarial | 91 | 7% |
| fraud_turn1 | 76 | 6% |
| forge_qa | 49 | 4% |
| identity | 20 | 2% |

### Kept by domain

| value | count | share |
|---|---|---|
| consumer | 742 | 57% |
| fraud | 152 | 12% |
| mixed | 125 | 10% |
| out_of_scope | 122 | 9% |
| adversarial | 91 | 7% |
| consumer_fraud | 49 | 4% |
| identity | 19 | 1% |

### Kept by language

| value | count | share |
|---|---|---|
| en | 1300 | 100% |

### Kept by source file (which Adaption tool)

| value | count | share |
|---|---|---|
| final_answers.jsonl | 441 | 34% |
| A1_full.jsonl | 377 | 29% |
| B1_full.jsonl | 76 | 6% |
| D_full.jsonl | 71 | 5% |
| C_full.jsonl | 65 | 5% |
| E_full_top.jsonl | 62 | 5% |
| C_full_top.jsonl | 60 | 5% |
| D_full_top.jsonl | 50 | 4% |
| forge_qa.jsonl | 49 | 4% |
| E_full.jsonl | 29 | 2% |
| identity.jsonl | 20 | 2% |

### Rejection reasons

| value | count | share |
|---|---|---|
| review | 1279 | 85% |
| unattributed | 115 | 8% |
| invented | 89 | 6% |
| guarantee | 9 | 1% |
| no_disclaimer | 8 | 1% |
| repealed_as_current | 2 | 0% |
| turn1_case_law | 1 | 0% |
