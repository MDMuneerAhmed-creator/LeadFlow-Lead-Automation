# Failure analysis

In the first offline run, L29 said “not urgent, next year.” v1 matched the word urgent without checking negation, assigning Hot instead of Warm. Its extracted timeline was also wrong. v2 checks explicit negation and later timing before accepting urgency. The comparison in results/evaluation.md records the rerun. The route was clarification in both versions because budget was missing.

An earlier implementation sent clear out of scope leads to review because confidence relied only on positive qualification fields. Explicit out of scope evidence now allows parking; messages with no useful evidence still go to review. The evaluator also originally compared unlabelled company/location fields against a four-field label; it now compares only labelled fields.

These are development examples, not a held out benchmark. The local extractor uses keywords and cannot reliably understand arbitrary paraphrases, complex negation or languages. The optional model can also misread text. Regex injection detection is incomplete; the schema, fixed scoring and templates limit what extracted text can control, but do not guarantee correctness. Review low confidence cases and evaluate on independent data before deployment.
