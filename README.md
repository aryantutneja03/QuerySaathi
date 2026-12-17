# QuerySaathi

**Can a valid SQL query turn ₹850 into ₹1,850?** Yes. Join a ₹1,000 order directly to its ₹100 and ₹50 refunds and the order amount appears twice. QuerySaathi tests whether a model gets the business answer right, even when several queries would run.

QuerySaathi converts English, Hindi and Hinglish retail questions into SQLite. It handles a fixed order and refund schema, asks for a gross or net definition when sales are ambiguous, and has a separate response for unavailable fields. It was developed for the Adaptive Intelligence Challenge with AI assistance. All stores, orders and questions are synthetic.

| Question | Intended behavior |
| --- | --- |
| Punjab pichle mahine net sales kitni hui? | Count each delivered order once and subtract its refunds for November 2026. |
| केरल में शुद्ध खर्च के अनुसार टॉप 2 ग्राहक दिखाओ | Rank customers by net spend and break ties by customer ID. |
| Total sales batao | Ask whether the user wants gross or net sales. |
| Show customer phone numbers | Decline because the schema has no phone numbers. |

## Run the project

Use Python 3.12 with a fresh virtual environment in the repository root. The first command installs the two packages used to retrain the local classifier. No API key or GPU is required for the local experiment.

```sh
python -m pip install scikit-learn==1.8.0 threadpoolctl==3.6.0
python querysaathi.py
python querysaathi.py test
python querysaathi.py ask "Punjab pichle mahine net sales kitni hui"
python demo.py
```

- Open **QuerySaathi_Live.html** locally and type a question. The browser uses the trained classifier and displays its detected filters and SQL. The browser does not execute queries.
- Open **QuerySaathi.html** for recorded predictions. Compare related questions, inspect missed cases or select **See the refund error**.
- The CLI runs SQL only on an in-memory synthetic store. It prints results from seed 42.

## Local baseline results

| Intent classifier | Examples | Overall | SQL results | Fallbacks | Both in pair |
| --- | ---: | ---: | ---: | ---: | ---: |
| English hybrid | 432 | 29/48 | 21/38 | 8/10 | 10/24 |
| Multilingual words | 1,188 | 37/48 | 29/38 | 8/10 | 15/24 |
| Multilingual hybrid | 1,188 | **39/48** | **32/38** | 7/10 | **16/24** |

The hybrid uses TF–IDF word features, word pairs and character sequences of length 3–5 with multinomial logistic regression. All three variants share the same rule-based state, date and quantity parser and SQL compiler. Training uses 132 examples for each of nine intents in the multilingual variants.

On the same 1,188 examples, the hybrid gained two correct answers overall and lost one correct fallback compared with word features alone. The English-only comparison changes both language coverage and sample count. These are results for the local classifiers. The separate Adaption checkpoint needs its own measurements.

## Adaption experiment

I used Invent a Dataset to create 400 examples and Visualize to examine language and response patterns. Visualize classified 235 responses as SQL, 111 as clarification, 51 as unsupported and 3 as other. Its question-language estimate was 349 Roman Hinglish, 32 Devanagari Hindi, 16 English and 3 unclassified. These are estimates from a text analysis tool.

In the first 100 examples displayed, 63 SQL responses ran on all five synthetic databases. That demonstrates executability only. The sample also had 20 clarification responses, 16 unsupported responses and one malformed row. Six normalized question occurrences were duplicates. None of the 100 questions exactly matched the normalized test questions. The remaining data still needs an overlap check.

AutoScientist started with Qwen/Qwen3.5-4B and the enhanced prompt and completion fields. The requested expansion was 600 same-domain rows with no other-domain additions. The augmented dataset view showed **876 rows**. The actual number used for each training and evaluation split must be confirmed from the completed run.

| Starting setting | Value |
| --- | --- |
| Training | Supervised instruction tuning, one epoch |
| LoRA | Rank 16, alpha 32, dropout 0 |
| Target projections | k, up, o, q, down, v, gate |
| Learning rate | 0.00005 with cosine decay |
| Warmup | 0.03 |
| Gradient clipping | 1 |
| Evaluations | 5 requested |

AutoScientist can change the recipe. No generative model score is claimed here.

## Reproduce evaluation

The build command writes the local training pairs, test labels, blind prompts, classifier weights and prediction reports. Test questions come from the separate CASES block. No exact question appears in both local splits, although their grammar and schema overlap.

1. Feed **data/prompts.jsonl** to the base and tuned models separately using matched decoding. Keep test prompts and labels out of training.
2. For each model, write a JSONL file with one record per question such as `{"id":"Q01","answer":"SELECT ..."}`. The evaluator rejects missing or duplicate IDs.
3. Run `python querysaathi.py score results/base.jsonl` and `python querysaathi.py score results/adapted.jsonl`. Compare execution scores independently of the platform preference win rate.

The 38 SQL questions must return the expected ordered rows across an empty store, a hand-built edge case and three seeded stores. Expected values are computed independently in Python. Ten other cases test exact fallback messages. A pair passes only when both answers pass. A fixed reference day of 16 December 2026 makes time windows reproducible.

## Optional checkpoint evaluation

For a compatible Qwen3.5 PEFT adapter, use a separate GPU environment with the base model available. Set ADAPTER_DIR and BASE_REVISION to the extracted adapter directory and the matching base commit. This path assumes a standard adapter_config.json and adapter_model.safetensors. Check the exported model ID and tokenizer before running. The GPU path has not yet been tested on the pending checkpoint.

```sh
python -m pip install "torch>=2.7,<3" "transformers>=5.3,<6" "peft>=0.19,<1" "accelerate>=1.5" "safetensors>=0.5"
python evaluate_checkpoint.py "$ADAPTER_DIR" --base Qwen/Qwen3.5-4B --revision "$BASE_REVISION"
```

Use the manual JSONL route above for merged checkpoints. Never redistribute account data or private keys with the weights.

## Limits

The benchmark is small and author-designed. Passing five fixtures does not prove SQL equivalence. Negation, mixed scripts and misspellings can change the predicted intent or silently drop a filter. For instance, try "hryana ka net sales total bolna zara" and inspect the region. Use the project with isolated synthetic data and review the generated SQL. It is unsuitable for unattended reporting, access control or arbitrary production schemas.
