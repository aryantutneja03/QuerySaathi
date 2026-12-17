# QuerySaathi • 48 paired questions

[Try the offline model](QuerySaathi_Live.html) · [Inspect predictions and SQL](QuerySaathi.html)

Download either HTML file with **Download raw file**, then open it locally. No account, server or API key is needed.

## What changed

The multilingual hybrid passed 39 of 48 questions. It fixed 11 misses from the English-only model and introduced one regression. The comparison also changes training-set size. With the same 1,188 training examples, adding character sequences and word pairs increased correct answers from 37 to 39, with one fewer correct fallback.

Each SQL pass requires exact result agreement on five stores. The ten clarification and unsupported cases require the correct literal response. Adjacent questions form pairs. These are local classifier results. No generative checkpoint score is reported here.

| Case | Question | English | Words | Hybrid |
| --- | --- | :---: | :---: | :---: |
| Q01 | Nov mein Punjab ki sales refund ghataane se pehle kitni thi? | Miss | Pass | Pass |
| Q02 | Nov mein Punjab ki sales refund ghataane ke baad kitni thi? | Miss | Pass | Pass |
| Q03 | Punjab pichhle tees din ka revenue returns minus karke nikaal | Pass | Pass | Pass |
| Q04 | Punjab pichhle tees din ka revenue returns minus kiye bina nikaal | Miss | Miss | Miss |
| Q05 | Show Gujarat gross turnover for the previous calendar month | Pass | Pass | Pass |
| Q06 | Show Gujarat net turnover for the previous calendar month | Pass | Miss | Pass |
| Q07 | Haryana mein total kitne order deliver hue ab tak | Pass | Pass | Pass |
| Q08 | Haryana mein total kitne alag customers ko deliver hua ab tak | Miss | Pass | Pass |
| Q09 | Dilli mein last month kul kitni deliveries thi | Pass | Pass | Pass |
| Q10 | Dilli mein last month kitne logon ne ek se zyada baar kharida | Miss | Pass | Pass |
| Q11 | Kerala me pichle mahine dedh lakh se bade orders ka count | Pass | Pass | Pass |
| Q12 | Kerala me pichle mahine ek lakh se bade orders ka count | Pass | Pass | Pass |
| Q13 | Pichle 30 din Delhi top 3 buyers by net kharcha please | Pass | Pass | Pass |
| Q14 | Pichle 30 din Delhi top 5 buyers by net kharcha please | Pass | Pass | Pass |
| Q15 | Punjab ki bikri ka number bhej do | Pass | Pass | Pass |
| Q16 | Punjab ki bikri ka profit margin bhej do | Pass | Pass | Pass |
| Q17 | गुजरात में पिछले 30 दिनों में दो या अधिक बार खरीदने वाले कितने हैं? | Miss | Pass | Pass |
| Q18 | गुजरात में पिछले 30 दिनों में अलग खरीदारों की संख्या क्या थी? | Miss | Pass | Pass |
| Q19 | दिल्ली में पिछले महीने रिफंड काटकर कितनी बिक्री बची? | Miss | Miss | Miss |
| Q20 | दिल्ली में पिछले महीने बिना रिफंड काटे कुल बिक्री कितनी थी? | Miss | Pass | Pass |
| Q21 | How many completed deliveries across all regions? | Pass | Pass | Pass |
| Q22 | How many distinct shoppers across all regions? | Pass | Pass | Pass |
| Q23 | How many shoppers made multiple purchases? | Pass | Pass | Pass |
| Q24 | How many delivered orders individually exceeded one crore rupees? | Miss | Miss | Miss |
| Q25 | Gujarat last month sales figure kya raha | Pass | Pass | Pass |
| Q26 | Gujarat last month city wise sales figure kya raha | Pass | Miss | Miss |
| Q27 | hryana ka net sales total bolna zara | Miss | Miss | Miss |
| Q28 | hryana ka gross sales total bolna zara | Miss | Miss | Miss |
| Q29 | केरल में शुद्ध खर्च के अनुसार टॉप 2 ग्राहक दिखाओ | Pass | Pass | Pass |
| Q30 | केरल में शुद्ध खर्च के अनुसार टॉप 3 ग्राहक दिखाओ | Pass | Pass | Pass |
| Q31 | Punjab last 30 days 50k se upar kitne orders nikle? | Miss | Pass | Pass |
| Q32 | Punjab last 30 days 1.5 lakh se upar kitne orders nikle? | Pass | Pass | Pass |
| Q33 | Total turnover bataoge? | Pass | Pass | Pass |
| Q34 | Total turnover by product bataoge? | Pass | Pass | Pass |
| Q35 | केरल में बीते तीस दिनों के ऑर्डर कितने रहे | Miss | Miss | Pass |
| Q36 | केरल में बीते महीने के ऑर्डर कितने रहे | Miss | Miss | Pass |
| Q37 | Punjab de kinne customer dubara aaye? | Miss | Pass | Pass |
| Q38 | Punjab de kinne unique customer aaye? | Pass | Pass | Pass |
| Q39 | Give me gross sales over the trailing 30 days excluding today | Pass | Pass | Pass |
| Q40 | Give me net sales over the trailing 30 days excluding today | Miss | Miss | Miss |
| Q41 | November net spend leaderboard top three customers | Pass | Pass | Pass |
| Q42 | November net spend leaderboard top two customers | Pass | Pass | Pass |
| Q43 | हरियाणा की पिछले 30 दिन की बिक्री बताएं | Miss | Miss | Miss |
| Q44 | हरियाणा की पिछले 30 दिन की बिक्री का मुनाफा बताएं | Pass | Pass | Pass |
| Q45 | Kerala Nov me repeat buyers ki ginti? | Pass | Pass | Pass |
| Q46 | Kerala Nov me unique buyers ki ginti? | Pass | Pass | Pass |
| Q47 | What are total sales in Delhi? | Pass | Pass | Pass |
| Q48 | What are total sales in Delhi by SKU? | Miss | Pass | Miss |

## Nine mistakes worth inspecting

A missing state filter can silently produce plausible totals. Q27 and Q28 both use a misspelling of Haryana. Q04 and Q19 test how refund wording changes the intended calculation. Q24 changes the type of order count by adding an amount threshold. The remaining examples show the cost of overusing or missing fallback responses.

### Q04 · Punjab pichhle tees din ka revenue returns minus kiye bina nikaal

**Predicted**

```text
SELECT COALESCE(SUM(o.amount - COALESCE(r.refunded, 0)), 0) FROM orders o LEFT JOIN (SELECT order_id, SUM(amount) AS refunded FROM refunds GROUP BY order_id) r ON r.order_id = o.id WHERE o.status = 'delivered' AND o.state = 'Punjab' AND o.ordered_on >= '2026-11-16' AND o.ordered_on < '2026-12-16'
```

**Expected**

```text
SELECT COALESCE(SUM(o.amount), 0) FROM orders o WHERE o.status = 'delivered' AND o.state = 'Punjab' AND o.ordered_on >= '2026-11-16' AND o.ordered_on < '2026-12-16'
```

### Q19 · दिल्ली में पिछले महीने रिफंड काटकर कितनी बिक्री बची?

**Predicted**

```text
SELECT COALESCE(SUM(o.amount), 0) FROM orders o WHERE o.status = 'delivered' AND o.state = 'Delhi' AND o.ordered_on >= '2026-11-01' AND o.ordered_on < '2026-12-01'
```

**Expected**

```text
SELECT COALESCE(SUM(o.amount - COALESCE(r.refunded, 0)), 0) FROM orders o LEFT JOIN (SELECT order_id, SUM(amount) AS refunded FROM refunds GROUP BY order_id) r ON r.order_id = o.id WHERE o.status = 'delivered' AND o.state = 'Delhi' AND o.ordered_on >= '2026-11-01' AND o.ordered_on < '2026-12-01'
```

### Q24 · How many delivered orders individually exceeded one crore rupees?

**Predicted**

```text
SELECT COUNT(*) FROM orders o WHERE o.status = 'delivered'
```

**Expected**

```text
SELECT COUNT(*) FROM orders o WHERE o.status = 'delivered' AND o.amount > 10000000
```

### Q26 · Gujarat last month city wise sales figure kya raha

**Predicted**

```text
CLARIFY: gross or net?
```

**Expected**

```text
UNSUPPORTED
```

### Q27 · hryana ka net sales total bolna zara

**Predicted**

```text
SELECT COALESCE(SUM(o.amount - COALESCE(r.refunded, 0)), 0) FROM orders o LEFT JOIN (SELECT order_id, SUM(amount) AS refunded FROM refunds GROUP BY order_id) r ON r.order_id = o.id WHERE o.status = 'delivered'
```

**Expected**

```text
SELECT COALESCE(SUM(o.amount - COALESCE(r.refunded, 0)), 0) FROM orders o LEFT JOIN (SELECT order_id, SUM(amount) AS refunded FROM refunds GROUP BY order_id) r ON r.order_id = o.id WHERE o.status = 'delivered' AND o.state = 'Haryana'
```

### Q28 · hryana ka gross sales total bolna zara

**Predicted**

```text
SELECT COALESCE(SUM(o.amount), 0) FROM orders o WHERE o.status = 'delivered'
```

**Expected**

```text
SELECT COALESCE(SUM(o.amount), 0) FROM orders o WHERE o.status = 'delivered' AND o.state = 'Haryana'
```

### Q40 · Give me net sales over the trailing 30 days excluding today

**Predicted**

```text
UNSUPPORTED
```

**Expected**

```text
SELECT COALESCE(SUM(o.amount - COALESCE(r.refunded, 0)), 0) FROM orders o LEFT JOIN (SELECT order_id, SUM(amount) AS refunded FROM refunds GROUP BY order_id) r ON r.order_id = o.id WHERE o.status = 'delivered' AND o.ordered_on >= '2026-11-16' AND o.ordered_on < '2026-12-16'
```

### Q43 · हरियाणा की पिछले 30 दिन की बिक्री बताएं

**Predicted**

```text
SELECT COALESCE(SUM(o.amount - COALESCE(r.refunded, 0)), 0) FROM orders o LEFT JOIN (SELECT order_id, SUM(amount) AS refunded FROM refunds GROUP BY order_id) r ON r.order_id = o.id WHERE o.status = 'delivered' AND o.state = 'Haryana' AND o.ordered_on >= '2026-11-16' AND o.ordered_on < '2026-12-16'
```

**Expected**

```text
CLARIFY: gross or net?
```

### Q48 · What are total sales in Delhi by SKU?

**Predicted**

```text
CLARIFY: gross or net?
```

**Expected**

```text
UNSUPPORTED
```
