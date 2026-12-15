# Dataset validation report

Input records: 2821  
Kept: 1576 (train 1576, dev 0)  
Rejected: 1245  
AutoScientist rows (one per assistant turn): 1576

### Kept by type

| value | count | share |
|---|---|---|
| multi_turn_final | 578 | 37% |
| consumer_turn1 | 374 | 24% |
| fraud_turn1 | 218 | 14% |
| complete_facts | 125 | 8% |
| out_of_scope | 121 | 8% |
| adversarial | 91 | 6% |
| forge_qa | 49 | 3% |
| identity | 20 | 1% |

### Kept by domain

| value | count | share |
|---|---|---|
| consumer | 736 | 47% |
| fraud | 434 | 28% |
| mixed | 125 | 8% |
| out_of_scope | 122 | 8% |
| adversarial | 91 | 6% |
| consumer_fraud | 49 | 3% |
| identity | 19 | 1% |

### Kept by language

| value | count | share |
|---|---|---|
| en | 1576 | 100% |

### Kept by source file (which Adaption tool)

| value | count | share |
|---|---|---|
| final_answers.jsonl | 437 | 28% |
| A1_full.jsonl | 374 | 24% |
| gen_fraud.jsonl | 284 | 18% |
| B1_full.jsonl | 75 | 5% |
| D_full.jsonl | 71 | 5% |
| C_full.jsonl | 65 | 4% |
| E_full_top.jsonl | 62 | 4% |
| C_full_top.jsonl | 60 | 4% |
| D_full_top.jsonl | 50 | 3% |
| forge_qa.jsonl | 49 | 3% |
| E_full.jsonl | 29 | 2% |
| identity.jsonl | 20 | 1% |

### Rejection reasons

| value | count | share |
|---|---|---|
| review | 1497 | 87% |
| unattributed | 118 | 7% |
| invented | 92 | 5% |
| guarantee | 9 | 1% |
| no_disclaimer | 8 | 0% |
| repealed_as_current | 2 | 0% |
| turn1_case_law | 1 | 0% |
