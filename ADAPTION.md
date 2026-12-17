# QuerySaathi on Adaption

## Experiment record • 17 December 2026

The training request was accepted. This file records the starting recipe. The platform may choose another recipe during its search. No completed checkpoint or generative model scores were available at packaging time.

| Setting | Recorded choice |
| --- | --- |
| Task | Instruction tuning for Indian retail SQLite |
| Input and answer | Enhanced prompt and enhanced completion |
| Training source | 400 invented examples plus 600 same-domain examples requested |
| Other-domain additions | 0 |
| Base model | Qwen/Qwen3.5-4B |
| Starting recipe | Supervised fine-tuning with LoRA, rank 16, alpha 32, one epoch |
| Learning rate | 0.00005 with cosine schedule and 0.03 warmup ratio |
| Evaluation | Five evaluations requested, with a separate local test protocol |
| Local baseline | Independently trained classifier with deterministic SQL assembly |

The complete starting parameters and synthetic data prompt follow below. The augmented view displayed 876 rows after generation. The 1,188 local examples in data/train.jsonl belong to a different experiment. They were not imported into this training job.

## Dataset review

The original dataset had 400 rows. Visualize classified 235 as SQL, 111 as clarification requests, 51 as unsupported and 3 as other. It labeled 349 questions as Roman Hinglish, 32 as Devanagari Hindi, 16 as English and 3 unclassifiable. These are automated classifications and differ substantially from the requested language proportions. The multilingual distribution is a limitation. Data quality and diversity scores shown by the platform were 8.7 and 0.06.

A separate sample check uses the first 100 rows the data viewer displayed. The sample contains the question after the shared prompt and the answer. For malformed prompts the extracted field may instead contain generation instructions. The row index is the viewer position in the sample and need not equal the chart's row ID.

- 63 SQL answers ran without error on all five fixtures, giving 315 successful executions. All 63 contained the word delivered. Neither check proves that they correctly implement the question.
- 20 responses exactly requested clarification, 16 declined and 1 was malformed. The malformed example remains in the sample to make the audit reproducible.
- The sample contained 94 unique normalized questions. None exactly matched a normalized question from the 48-case test set. The rest of the generated rows and the 600 additions have not been checked for overlap. Do not claim an uncontaminated test split for the generative model.

The audit covered only the first 100 visible examples of the original 400. This repository generates a separate set of local examples. The same generation prompt may produce different data on a new run.

## After export

Compare the original model and the released adapter on the same prompts. Use a matching model revision and identical decoding. Keep AutoScientist's preference win rate distinct from the SQL result-match rate. For a standard Qwen3.5 PEFT safetensors adapter see evaluate_checkpoint.py after building the benchmark and following the README. The optional GPU workflow requires matching adapter keys, full-model or text-only class, tokenizer and revision. Inspect warnings about missing or unexpected keys. This integration is untested against the pending export. For a merged model or an incompatible adapter use the JSONL scoring route described in README.md.

[Qwen model card](https://huggingface.co/Qwen/Qwen3.5-4B) · [Model classes](https://huggingface.co/docs/transformers/en/model_doc/qwen3_5) · [AutoScientist walkthrough](https://docs.adaptionlabs.ai/runbooks/autoscientist-app-walkthrough/)


## Exact dataset generation brief

```text
QuerySaathi: generate 400 diverse instruction-response pairs for a small bilingual text-to-SQL model serving Indian retail analysts. Each user instruction is the following fixed contract verbatim followed by a newline, "Question: " and one natural business question.
SQLite. orders(id INTEGER PRIMARY KEY, customer_id INTEGER, state TEXT, ordered_on TEXT, status TEXT, amount INTEGER), refunds(order_id INTEGER, amount INTEGER). All fields non-null. Amounts are whole INR. An order may have zero or multiple refund rows. Include only status='delivered'. State values: Punjab, Haryana, Delhi, Gujarat, Kerala. Dates ISO YYYY-MM-DD. Today 2026-12-16. Last month = November 2026; past 30 days exclude today; otherwise all dates. Gross sales = sum of order amounts before refunds. Net sales = gross less all refunds on those orders. Return zero for empty sums. Customers are distinct. Repeat customers have at least two qualifying orders. Top N customers by net spend: return customer_id and net spend, descending by spend then ascending customer_id. Use integer INR (1 lakh=100000, 1 crore=10000000). Reply with one SQLite SELECT or WITH query only. If sales is ambiguous between gross and net reply exactly CLARIFY: gross or net? If requested fields are unavailable reply exactly UNSUPPORTED.
Use 60% casual Roman Hinglish with regional phrasing, typos and Hindi number words, 20% Hindi Devanagari, 20% English. Use minimal pairs changing a single business detail. Cover total gross, total net, count orders, count distinct buyers, count repeat buyers, top 2/3/5 buyers by net, and counts of orders above explicit gross thresholds e.g. 50 hazaar, 1.5 lakh. Vary state and time filters. 10% ambiguous sales requiring CLARIFY: gross or net? and 10% missing columns (profit, phone, city, product) requiring UNSUPPORTED. No names or personal data. For SQL answers use exact schema, no markdown or explanation. Use inclusive lower, exclusive upper dates (last 30 days = 2026-11-16 to before 2026-12-16); preaggregate refunds by order_id then LEFT JOIN or use correlated subquery with COALESCE, never multiply gross or lose orders without refunds. Count repeat buyers via grouped subquery HAVING COUNT(*)>=2. Return one scalar except for rankings. No fabricated columns, no writes, no duplicate questions.
```

## Initial AutoScientist parameters

```json
{
  "model": "Qwen/Qwen3.5-4B",
  "hyperparams": {
    "base_model_size": "4B",
    "n_epochs": 1,
    "batch_size": "max",
    "learning_rate": 0.00005,
    "lora": true,
    "lora_r": 16,
    "lora_alpha": 32,
    "lora_dropout": 0,
    "lora_trainable_modules": "k_proj,up_proj,o_proj,q_proj,down_proj,v_proj,gate_proj",
    "lr_scheduler_type": "cosine",
    "min_lr_ratio": 0.1,
    "scheduler_num_cycles": 0.5,
    "warmup_ratio": 0.03,
    "max_grad_norm": 1,
    "weight_decay": 0,
    "n_evals": 5,
    "training_method": "sft",
    "train_on_inputs": false
  }
}
```

## Local benchmark integrity

SHA-256 for the UTF-8 prompts used in the local comparison, including line endings

`141a90ea22e97162fb8752afb6ed0d8f84f5b1bb9f5fd328c2c82f8164846fc0`
