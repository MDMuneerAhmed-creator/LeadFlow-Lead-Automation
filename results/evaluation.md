# Evaluation report

Backend: offline. Synthetic labelled fixtures; same ordered stream for both variants.

| Variant | Accuracy | Hot recall | Field accuracy | Routing | Duplicates | Mean ms | Cost/lead |
|---|---:|---:|---:|---:|---:|---:|---:|
| v1 | 95.8% | 100.0% | 99.3% | 100.0% | 100.0% | 0.09 | $0.000000 |
| v2 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 0.07 | $0.000000 |

Rows are gold, columns predicted. Guarded cases without a score are excluded from the matrix; repeated events count as cases. Field accuracy covers six fields, including null company/location values.

## v1

| Gold / predicted | Hot | Warm | Cold |
|---|---:|---:|---:|
| Hot | 8 | 0 | 0 |
| Warm | 1 | 9 | 0 |
| Cold | 0 | 0 | 6 |

| Class | Precision | Recall |
|---|---:|---:|
| Hot | 88.9% | 100.0% |
| Warm | 100.0% | 90.0% |
| Cold | 100.0% | 100.0% |

### Exceptions

- L29: expected Warm / clarify; got Hot / clarify. Fields: {'authority': 'decision', 'budget': 'unknown', 'company': None, 'location': None, 'need': 'defined', 'timeline': 'urgent'}.

## v2

| Gold / predicted | Hot | Warm | Cold |
|---|---:|---:|---:|
| Hot | 8 | 0 | 0 |
| Warm | 0 | 10 | 0 |
| Cold | 0 | 0 | 6 |

| Class | Precision | Recall |
|---|---:|---:|
| Hot | 100.0% | 100.0% |
| Warm | 100.0% | 100.0% |
| Cold | 100.0% | 100.0% |

### Exceptions

No observed exceptions.

## Interpretation

The offline variants are deterministic proxies for the versioned prompts, not measured LLM performance. v2 adds negation handling. The live backend requires an API key. Latency includes processing and simulated delivery; it is not production latency.

Prefer v2 for its explicit evidence and negation instructions. The offline comparison supports the negation rule only; validate the actual prompts on independent data before choosing a live model. See [failure analysis](../docs/failure-analysis.md).

The 31-case stream includes clear, ambiguous, duplicate, adversarial and noisy enquiries. Guarded cases are included in routing accuracy but omitted from score accuracy. Duplicate correctness checks identity and the number of outbox entries. Zero API cost applies only to the offline run.
