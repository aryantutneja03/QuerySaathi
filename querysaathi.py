"""QuerySaathi. Reproducible local baseline, SQL fixtures and paired evaluation.

Run python querysaathi.py --help. No customer records or network calls.
"""
import argparse
import unittest
import collections, json, random, sqlite3, re
from pathlib import Path
ROOT=Path(__file__).resolve().parent
CONTRACT="""SQLite. orders(id INTEGER PRIMARY KEY, customer_id INTEGER, state TEXT, ordered_on TEXT, status TEXT, amount INTEGER), refunds(order_id INTEGER, amount INTEGER). All fields non-null. Amounts are whole INR. An order may have zero or multiple refund rows. Include only status='delivered'. State values: Punjab, Haryana, Delhi, Gujarat, Kerala. Dates ISO YYYY-MM-DD. Today 2026-12-16. Last month = November 2026; past 30 days exclude today; otherwise all dates. Gross sales = sum of order amounts before refunds. Net sales = gross less all refunds on those orders. Return zero for empty sums. Customers are distinct. Repeat customers have at least two qualifying orders. Top N customers by net spend: return customer_id and net spend, descending by spend then ascending customer_id. Use integer INR (1 lakh=100000, 1 crore=10000000). Reply with one SQLite SELECT or WITH query only. If sales is ambiguous between gross and net reply exactly CLARIFY: gross or net? If requested fields are unavailable reply exactly UNSUPPORTED."""
STATES=['Punjab','Haryana','Delhi','Gujarat','Kerala']
BOUNDS={'month':('2026-11-01','2026-12-01'),'rolling':('2026-11-16','2026-12-16')}
CONTROL={'clarify':'CLARIFY: gross or net?', 'unsupported':'UNSUPPORTED'}
def prompt(question):
    return CONTRACT+'\nQuestion: '+question
def compile_sql(intent, state='', period='all', n=0):
    if intent in CONTROL: return CONTROL[intent]
    if state not in STATES+[''] or period not in [*BOUNDS,'all']: raise ValueError('Invalid scope')
    where="o.status = 'delivered'"
    if state: where+=f" AND o.state = '{state}'"
    if period in BOUNDS:
        lo,hi=BOUNDS[period]
        where+=f" AND o.ordered_on >= '{lo}' AND o.ordered_on < '{hi}'"
    source=' FROM orders o WHERE '+where
    if intent=='orders': return 'SELECT COUNT(*)'+source
    if intent=='buyers': return 'SELECT COUNT(DISTINCT o.customer_id)'+source
    if intent=='repeat':
        return 'SELECT COUNT(*) FROM (SELECT o.customer_id'+source+' GROUP BY o.customer_id HAVING COUNT(*) >= 2)'
    if intent=='above': return 'SELECT COUNT(*)'+source+f' AND o.amount > {int(n)}'
    if intent=='gross': return 'SELECT COALESCE(SUM(o.amount), 0)'+source
    join=' FROM orders o LEFT JOIN (SELECT order_id, SUM(amount) AS refunded FROM refunds GROUP BY order_id) r ON r.order_id = o.id WHERE '+where
    net='SUM(o.amount - COALESCE(r.refunded, 0))'
    if intent=='net': return 'SELECT COALESCE('+net+', 0)'+join
    if intent=='top': return 'SELECT o.customer_id, '+net+' AS net_spend'+join+f' GROUP BY o.customer_id ORDER BY net_spend DESC, o.customer_id ASC LIMIT {int(n)}'
    raise ValueError(intent)
class World:
    def __init__(self,seed):
        rng=random.Random(seed)
        self.orders=[];self.refunds=[]
        dates=['2026-10-31','2026-11-01','2026-11-15','2026-11-16','2026-11-30','2026-12-01','2026-12-15','2026-12-16']
        for i in range(0 if seed==0 else 35 if seed==1 else 265):
            state=STATES[i%5]
            if seed==1:
                buyer=[1,1,2,3,4,5,6][i//5]
                day=['2026-11-16','2026-11-30','2026-11-16','2026-11-15','2026-12-01','2026-12-16','2026-11-20'][i//5]
                value=[1000,150,1000,50000,150000,10000000,800000][i//5]
                status='cancelled' if i//5==6 else 'delivered'
                parts=[100,50] if i<5 else []
            else:
                buyer=rng.randrange(1,14);day=rng.choice(dates)
                status=rng.choice(['delivered']*5+['pending','cancelled'])
                value=rng.choice([50000,100000,150000,10000000,10000001,rng.randrange(100,200000)])
                parts=[rng.randrange(1,value//4) for _ in range(rng.randrange(4))]
            self.orders.append((i+1,buyer,state,day,status,value))
            self.refunds.extend((i+1,p) for p in parts)
        self.db=sqlite3.connect(':memory:')
        self.db.executescript('CREATE TABLE orders(id INTEGER PRIMARY KEY,customer_id INTEGER,state TEXT,ordered_on TEXT,status TEXT,amount INTEGER); CREATE TABLE refunds(order_id INTEGER,amount INTEGER);')
        self.db.executemany('INSERT INTO orders VALUES(?,?,?,?,?,?)',self.orders)
        self.db.executemany('INSERT INTO refunds VALUES(?,?)',self.refunds)
        self.db.commit()
        self.db.execute("PRAGMA query_only=ON")
        self.db.execute("PRAGMA trusted_schema=OFF")
        self.db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,100000)
        self.db.setlimit(sqlite3.SQLITE_LIMIT_COLUMN,10)
        self.db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH,4000)
        self.db.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH,40)
        self.db.set_authorizer(authorize)
    def oracle(self,intent,state='',period='all',n=0):
        if intent in CONTROL: return CONTROL[intent]
        lo,hi=BOUNDS.get(period,('','z'))
        refunded=collections.Counter()
        for key,amt in self.refunds: refunded[key]+=amt
        counts=collections.Counter();net=collections.Counter();values=[]
        for key,buyer,region,day,status,amt in self.orders:
            if status!='delivered' or (state and state!=region) or not lo<=day<hi:continue
            values.append(amt);counts[buyer]+=1;net[buyer]+=amt-refunded[key]
        if intent=='top':return sorted(net.items(),key=lambda x:(-x[1],x[0]))[:n]
        return [({'gross':sum(values),'net':sum(net.values()),'buyers':len(counts),
                  'repeat':sum(v>=2 for v in counts.values()),'orders':len(values),
                  'above':sum(v>n for v in values)}[intent],)]
    def run(self,sql):
        if sql in CONTROL.values(): return sql
        if not re.match(r'(?is)^\s*(select|with)\b',sql) or len(sql)>4000:raise ValueError('Expected one read-only SQL query')
        budget=iter(range(2000))
        self.db.set_progress_handler(lambda: next(budget,None) is None,500)
        try:
            rows=self.db.execute(sql).fetchmany(101)
            if len(rows)>100:raise ValueError('Too many rows')
            return rows
        finally:self.db.set_progress_handler(None,0)
def authorize(action,a,b,db,source):
    if action==sqlite3.SQLITE_SELECT:return sqlite3.SQLITE_OK
    if action==sqlite3.SQLITE_READ and a in ('orders','refunds'): return sqlite3.SQLITE_OK
    if action==sqlite3.SQLITE_FUNCTION and b in ('sum','count','ifnull','coalesce','total','round','date','strftime','substr','lower','upper','min','max','cast','row_number','rank','dense_rank','nullif','abs','iif','julianday','trim','replace'):return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY
def worlds():return [World(seed) for seed in (0,1,17,42,209)]
def read(path):return [json.loads(line) for line in (ROOT/path).read_text().splitlines() if line.strip()]
def write(path,rows):(ROOT/path).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))


# 1. Original templates and 48 evaluation questions
# -------------------------------------------------------------------

CASES = """gross|Punjab|month|0|Nov mein Punjab ki sales refund ghataane se pehle kitni thi?
net|Punjab|month|0|Nov mein Punjab ki sales refund ghataane ke baad kitni thi?
net|Punjab|rolling|0|Punjab pichhle tees din ka revenue returns minus karke nikaal
gross|Punjab|rolling|0|Punjab pichhle tees din ka revenue returns minus kiye bina nikaal
gross|Gujarat|month|0|Show Gujarat gross turnover for the previous calendar month
net|Gujarat|month|0|Show Gujarat net turnover for the previous calendar month
orders|Haryana|all|0|Haryana mein total kitne order deliver hue ab tak
buyers|Haryana|all|0|Haryana mein total kitne alag customers ko deliver hua ab tak
orders|Delhi|month|0|Dilli mein last month kul kitni deliveries thi
repeat|Delhi|month|0|Dilli mein last month kitne logon ne ek se zyada baar kharida
above|Kerala|month|150000|Kerala me pichle mahine dedh lakh se bade orders ka count
above|Kerala|month|100000|Kerala me pichle mahine ek lakh se bade orders ka count
top|Delhi|rolling|3|Pichle 30 din Delhi top 3 buyers by net kharcha please
top|Delhi|rolling|5|Pichle 30 din Delhi top 5 buyers by net kharcha please
clarify|Punjab|all|0|Punjab ki bikri ka number bhej do
unsupported|Punjab|all|0|Punjab ki bikri ka profit margin bhej do
repeat|Gujarat|rolling|0|गुजरात में पिछले 30 दिनों में दो या अधिक बार खरीदने वाले कितने हैं?
buyers|Gujarat|rolling|0|गुजरात में पिछले 30 दिनों में अलग खरीदारों की संख्या क्या थी?
net|Delhi|month|0|दिल्ली में पिछले महीने रिफंड काटकर कितनी बिक्री बची?
gross|Delhi|month|0|दिल्ली में पिछले महीने बिना रिफंड काटे कुल बिक्री कितनी थी?
orders||all|0|How many completed deliveries across all regions?
buyers||all|0|How many distinct shoppers across all regions?
repeat||all|0|How many shoppers made multiple purchases?
above||all|10000000|How many delivered orders individually exceeded one crore rupees?
clarify|Gujarat|month|0|Gujarat last month sales figure kya raha
unsupported|Gujarat|month|0|Gujarat last month city wise sales figure kya raha
net|Haryana|all|0|hryana ka net sales total bolna zara
gross|Haryana|all|0|hryana ka gross sales total bolna zara
top|Kerala|all|2|केरल में शुद्ध खर्च के अनुसार टॉप 2 ग्राहक दिखाओ
top|Kerala|all|3|केरल में शुद्ध खर्च के अनुसार टॉप 3 ग्राहक दिखाओ
above|Punjab|rolling|50000|Punjab last 30 days 50k se upar kitne orders nikle?
above|Punjab|rolling|150000|Punjab last 30 days 1.5 lakh se upar kitne orders nikle?
clarify||all|0|Total turnover bataoge?
unsupported||all|0|Total turnover by product bataoge?
orders|Kerala|rolling|0|केरल में बीते तीस दिनों के ऑर्डर कितने रहे
orders|Kerala|month|0|केरल में बीते महीने के ऑर्डर कितने रहे
repeat|Punjab|all|0|Punjab de kinne customer dubara aaye?
buyers|Punjab|all|0|Punjab de kinne unique customer aaye?
gross||rolling|0|Give me gross sales over the trailing 30 days excluding today
net||rolling|0|Give me net sales over the trailing 30 days excluding today
top||month|3|November net spend leaderboard top three customers
top||month|2|November net spend leaderboard top two customers
clarify|Haryana|rolling|0|हरियाणा की पिछले 30 दिन की बिक्री बताएं
unsupported|Haryana|rolling|0|हरियाणा की पिछले 30 दिन की बिक्री का मुनाफा बताएं
repeat|Kerala|month|0|Kerala Nov me repeat buyers ki ginti?
buyers|Kerala|month|0|Kerala Nov me unique buyers ki ginti?
clarify|Delhi|all|0|What are total sales in Delhi?
unsupported|Delhi|all|0|What are total sales in Delhi by SKU?"""
LANG={
'en':{
'gross':'Gross revenue please|Total before any returns|What were gross sales?|Order value before refunds|Revenue before deductions|Total gross sales in INR|Gross turnover please|Sales before subtracting returns',
'net':'Net sales value|What was net revenue?|Sales after removing refunds|How much after returns?|Total net collection|Net turnover in INR|Billed amount less all returns|What revenue remained after refunds?',
'orders':'Count all delivered orders|Number of deliveries|How many orders were delivered?|Order volume by count|Total completed orders|Count the orders|How many shipments got delivered?|Order count so far',
'buyers':'Count distinct buyers|Unique customer count|How many different people purchased?|Number of distinct shoppers|Unique buyers please|Count customers once each|Number of individual customers|How many separate customers?',
'repeat':'Count repeat customers|Number of repeat buyers|How many people came back to order?|How many purchased twice or more?|Customers with multiple deliveries count|Count returning shoppers|Count buyers with two or more orders|How many customers placed several orders?',
'top':'Top {} customers by net spend|Rank the top {} net spenders|List {} highest spending buyers net of refunds|Show {} leading customers by net sales|Top {} shoppers by net purchases|Which {} buyers have the largest net spend?|Give {} top accounts ranked by net value|Net spend ranking top {}',
'above':'Number of orders over {}|Count orders larger than {} gross|How many orders above {} before refunds?|Count purchases exceeding {}|How many individual orders above {}?|Count bills greater than {}|Orders strictly over {} count|Give count of orders above {} INR',
'clarify':'Sales?|How much did we sell?|Sales number|Show revenue|Total sales amount please|How much was turnover?|Give total sales|What was the sales figure?',
'unsupported':'Show customer phone numbers|Which SKU sells best?|Calculate profit by order|Customer email list|City wise turnover|Sales per product|Compute gross margin|How many orders by delivery city?'},
'hi':{
'gross':'सकल बिक्री कितनी थी|रिफंड से पहले की बिक्री|कुल ग्रॉस सेल्स|रिफंड घटाए बिना कितनी बिक्री हुई',
'net':'शुद्ध बिक्री बताएं|रिफंड घटाकर बिक्री कितनी है|नेट सेल्स दिखाओ|रिफंड के बाद की कमाई',
'orders':'ऑर्डर की गिनती|कितने ऑर्डर डिलीवर हुए|कुल ऑर्डर बताओ|डिलीवरी की संख्या',
'buyers':'अलग अलग ग्राहक कितने थे|कितने अलग खरीदार आए|यूनिक ग्राहक गिनो|अलग ग्राहकों की संख्या बताओ',
'repeat':'दोबारा खरीदने वाले कितने लोग थे|कितने ग्राहकों ने कम से कम दो बार खरीदा|दो या ज्यादा ऑर्डर वाले ग्राहक गिनो|रिपीट खरीदारों की संख्या',
'top':'नेट खर्च में टॉप {} खरीदार|शुद्ध खर्च में पहले {} ग्राहक|नेट खर्च वाले शीर्ष {} ग्राहक|किसका शुद्ध खर्च सबसे ज्यादा था टॉप {}',
'above':'{} से अधिक के कितने ऑर्डर हैं|{} से ऊपर कितने बिल|{} से ज्यादा मूल्य के ऑर्डर गिनो|{} से बड़े कितने ऑर्डर',
'clarify':'बिक्री कितनी हुई|कुल बिक्री दिखाओ|कितना बिका|सेल्स कितनी थी',
'unsupported':'शहर के हिसाब से बिक्री|कुल मुनाफा दिखाओ|ग्राहकों का फोन नंबर|उत्पाद के अनुसार बिक्री'},
'mix':{
'gross':'Gross sale kitni bani|Refund se pehle total dikhao|Bina returns ghataye total sales|gross revenue btao|refund kaate bina kitne ki bikri thi|gross amount jod do|kitna becha tha refund se phle|total bikri before refunds|gross sales ka sum|sales mein returns mat ghatao',
'net':'Refund minus karke revenue bata|net sales kitni hui|refund ke baad ka total batao|returns hata ke kitni sale bachi|net collection nikaalo|shuddh bikri kitni rahi|net bikri kitni bachi|net revenue ka sum de|refund ghatake sale bta|sale after refunds dikha',
'orders':'kitne orders deliver hue|total order count bta|deliveries gin do|kul kitne orders aaye the|orders ka total number|kitne order poore hue|kitni deliveries hui|order ki ginti kya h|orders count krdo|orders kitne bane',
'buyers':'unique buyers kitne hain|alag alag customer gin|kitne distinct customers aaye|alag kharidaar kitne the|ek customer ko ek baar gin|unique logo ka count|customer count unique chahiye|kitne alag buyers the|kitne log aaye unique|unique shoppers btao',
'repeat':'repeat customers kitne hain|2 baar ya zyada kharidne wale kitne|kitne customer dobara order kiye|multiple orders wale buyers gin|kaun kitne log wapas aaye count|do ya adhik orders wale kitne log|repeat buyers count bta|kitne grahak dubara kharidne aaye|do baar se kam nahi kharida aise kitne log|repeat customer ki sankhya',
'top':'top {} buyers net spend ke hisab se|net kharche wale top {} customer|sabse zyada net spend karne wale {} buyer|net amount pe top {} dikhao|net sales se {} best customers|top {} clients net payments se|net spend mein aage wale {} log|refund ke baad top {} kharidaar|net ke hisaab se top {} customers|{} highest net spenders dikha',
'above':'{} se upar orders gin|{} se jyada ke kitne bill|kitne order {} se bade hain|{} cross karne wale orders kitne|order value {} se zyada ka count|{} ke upar kitne orders hue|{} se adhik kitne orders the|{} se bade bill gin|kitne orders above {}|{} se mehange orders kitne',
'clarify':'sales bata yaar|kitne ki bikri hui|total kitna becha|revenue bta|sales ka total kya hai|sales figure nikaal|turnover kya tha|kitni sale bani|bikri btao|sale kitni thi',
'unsupported':'profit margin kitna hai|product ki sales bata|city wise kitna becha|buyer ka phone number|sabse badhiya SKU|munafa batao|city ke hisaab se revenue|kaunsa product bika|email ID nikaal|kis shehar mein kitna profit'}}
HI=['पंजाब','हरियाणा','दिल्ली','गुजरात','केरल']
PER={'en':['','last month','last 30 days'],'hi':['','पिछले महीने','पिछले 30 दिनों में'],'mix':['','pichle mahine','pichhle 30 din']}
def build():
    dbs=worlds(); rows=[];seen=set();rng=random.Random(142)
    for lang,tasks in LANG.items():
        for intent,phrases in tasks.items():
            for j,phrase in enumerate(phrases.split('|')):
                for p,period in enumerate(['all','month','rolling']):
                    for k in range(2):
                        idx=(j+2*p+3*k)%6
                        state=(STATES+[''])[idx]
                        loc=(HI+[''])[idx] if lang=='hi' else state
                        n=0; val=''
                        if intent=='top':n=rng.choice([2,3,5]);val=str(n)
                        if intent=='above':
                            n,val=rng.choice([(50000,'50,000'),(150000,'1.5 lakh'),(100000,'1 lakh'),(10000000,'1 crore'),(50000,'50 hazaar')])
                            if lang=='hi':val=str(n)
                        pieces=[loc,PER[lang][p],phrase.format(val)]
                        if rng.random()<.5:pieces=pieces[2:]+pieces[:2]
                        q=' '.join(filter(bool,pieces))
                        if q in seen: continue
                        seen.add(q)
                        spec=[intent,state,period,n]
                        sql=compile_sql(*spec)
                        for db in dbs:assert db.run(sql)==db.oracle(*spec),(q,sql)
                        rows.append(dict(question=q,language=lang,spec=spec,answer=sql))
    rng.shuffle(rows)
    write('data/train.jsonl',rows)
    write('data/instructions.jsonl',({'messages':[{'role':'user','content':prompt(r['question'])},{'role':'assistant','content':r['answer']}]} for r in rows))
    cases=[]
    for i,line in enumerate(CASES.splitlines()):
        intent,state,period,n,q=line.split('|');spec=[intent,state,period,int(n)]
        assert q not in seen
        sql=compile_sql(*spec)
        for db in dbs:assert db.run(sql)==db.oracle(*spec),(q,sql)
        cases.append(dict(id=f'Q{i+1:02}',question=q,spec=spec,answer=sql))
    write('data/test.jsonl',cases)
    write('data/prompts.jsonl',({'id':r['id'],'prompt':prompt(r['question'])} for r in cases))
    print(len(rows),'train,',len(cases),'test. Gold answers verified on',len(dbs),'databases')


# 2. Local inference and training
# -------------------------------------------------------------------

import math, unicodedata
ALIASES={'Punjab':'punjab|panjab|पंजाब','Delhi':'delhi|dilli|दिल्ली','Haryana':'haryana|हरियाणा','Gujarat':'gujarat|gujrat|गुजरात','Kerala':'kerala|keral|केरल'}
DATES={'rolling':r'(?:30|tees|तीस|thirty)\s*(?:days?|din|दिन)', 'month':r'\bnov(?:ember)?\b|नवंबर|months?|mahin\w*|maheen\w*|महीन\S*'}
NUMBERS={'one':'1','ek':'1','एक':'1','two':'2','दो':'2','three':'3','teen':'3','तीन':'3','five':'5','पांच':'5','डेढ़':'1.5','dedh':'1.5','fifty':'50','pachaas':'50'}
def parse(q):
    text=unicodedata.normalize('NFC',q).casefold()
    text=re.sub(r'(?<=\d),(?=\d)','',text)
    state='';period='all'
    for s,regex in ALIASES.items():
        if re.search(regex,text):state=s;text=re.sub(regex,' ',text);break
    for p,regex in DATES.items():
        if re.search(regex,text):period=p;text=re.sub(regex,' ',text);break
    text=' '.join(text.split())
    return text,state,period
def size(text):
    s=' '.join(NUMBERS.get(w,w) for w in re.sub(r'[?!।]',' ',text).split())
    m=re.search(r'(\d+(?:\.\d+)?)\s*(crores?|cr\b|करोड़|lakhs?|lacs?|लाख|k\b|thousand|haza+r|हजार|हज़ार)?',s)
    if not m:return 0
    u=m[2] or ''
    return int(float(m[1])*(1 if not u else 10**7 if u.startswith(('cr','करोड़')) else 10**5 if u.startswith(('l','लाख')) else 1000))
def features(text,mode):
    toks=re.findall(r'[a-z0-9]+|[\u0900-\u097F]+',text)
    feats=['w:'+t for t in toks]
    if mode=='hybrid':
        line=' '+' '.join(toks)+' '
        feats += ['c:'+line[i:i+n] for n in (3,4,5) for i in range(len(line)+1-n)]
        feats += ['b:'+a+' '+b for a,b in zip(toks,toks[1:])]
    return collections.Counter(feats)
def infer(q,model):
    text,state,period=parse(q)
    counts=features(text,model['mode']); terms=model['terms']
    vector={f:(1+math.log(c))*terms[f][0] for f,c in counts.items() if f in terms}
    norm=math.sqrt(sum(v*v for v in vector.values())) or 1
    scores=[b+sum(x*terms[f][i+1] for f,x in vector.items())/norm for i,b in enumerate(model['bias'])]
    best=max(range(len(scores)),key=scores.__getitem__)
    intent=model['classes'][best]
    n=size(text) if intent in ('top','above') else 0
    if not vector or (intent=='top' and not 1<=n<=100) or (intent=='above' and not 0<n<=10**12):intent='unsupported'
    return compile_sql(intent,state,period,n)
def fit(rows,mode):
    from sklearn.feature_extraction.text import TfidfTransformer
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.linear_model import LogisticRegression
    from threadpoolctl import threadpool_limits
    vocab=DictVectorizer()
    matrix=vocab.fit_transform([features(parse(r['question'])[0],mode) for r in rows])
    tfidf=TfidfTransformer(sublinear_tf=True)
    x=tfidf.fit_transform(matrix)
    with threadpool_limits(limits=1):
        clf=LogisticRegression(C=5,max_iter=300,random_state=87).fit(x,[r['spec'][0] for r in rows])
    return dict(mode=mode,classes=clf.classes_.tolist(),bias=clf.intercept_.round(7).tolist(),
        terms={f:[round(float(tfidf.idf_[i]),7),*clf.coef_[:,i].round(7).tolist()] for f,i in vocab.vocabulary_.items()})

def train_models():

    rows=read('data/train.jsonl');tests=read('data/test.jsonl')
    for name,train,mode in [('english',[r for r in rows if r['language']=='en'],'hybrid'),('word',rows,'word'),('multilingual',rows,'hybrid')]:
        model=fit(train,mode)
        if name=='multilingual':(ROOT/'weights.json').write_text(json.dumps(model,ensure_ascii=False,separators=(',',':')))
        write(f'results/{name}.jsonl',({'id':r['id'],'answer':infer(r['question'],model)} for r in tests))
        print(name,len(train),len(model['terms']))


# 3. Test-set scoring, controls and regression tests
# -------------------------------------------------------------------

def evaluate(path):
    cases=read('data/test.jsonl')
    items=read(path)
    preds={r['id']:r['answer'] for r in items}
    if len(preds)!=len(items) or preds.keys()!={r['id'] for r in cases}: raise ValueError('Expected exactly one prediction for each of the 48 IDs')
    dbs=worlds();details=[]
    for case in cases:
        ans=preds[case['id']].strip()
        target=case['spec']; ctrl=target[0] in CONTROL
        expected=[d.oracle(*target) for d in dbs]
        try:
            actual=[d.run(ans) for d in dbs]
            ok=expected==actual
            reason='match' if ok else 'wrong action' if ctrl or ans in CONTROL.values() else 'wrong result'
        except (sqlite3.Error,ValueError,UnicodeError) as exc:
            ok=False;reason='invalid SQL: '+str(exc)[:130];actual=[]
        details.append(dict(**case,predicted=ans,passed=ok,reason=reason,example=actual[3] if actual else None,expected=expected[3]))
    sql=[r for r in details if r['spec'][0] not in CONTROL]
    guard=[r for r in details if r['spec'][0] in CONTROL]
    def count(rows):return [sum(r['passed'] for r in rows),len(rows)]
    metrics=dict(overall=count(details),sql=count(sql),fallback=count(guard),pairs=[sum(a['passed'] and b['passed'] for a,b in zip(details[::2],details[1::2])),len(details)//2])
    return dict(metrics=metrics,details=details)
class Checks(unittest.TestCase):
    def test_wrong_join(self):
        d=World(1)
        naive="SELECT SUM(o.amount - COALESCE(r.amount,0)) FROM orders o LEFT JOIN refunds r ON r.order_id=o.id WHERE o.id=1"
        self.assertEqual(d.run(naive),[(1850,)])
        self.assertEqual(d.run(compile_sql('net','Punjab','month').replace("o.status =", "o.id=1 AND o.status =")),[(850,)])
    def test_repeat(self):
        self.assertEqual(World(1).run(compile_sql('repeat','Punjab','month')),[(1,)])
    def test_tie(self):
        self.assertEqual(World(1).run(compile_sql('top','Punjab','month',3)),[(3,50000),(1,1000),(2,1000)])
    def test_controls(self):
        for sql in ['DELETE FROM orders','PRAGMA user_version','SELECT * FROM sqlite_master','SELECT * FROM orders; DROP TABLE orders','WITH x AS (SELECT 1) DELETE FROM orders','SELECT randomblob(1000000)']:
            with self.assertRaises((ValueError,sqlite3.Error)):World(0).run(sql)
    def test_all_different_questions(self):
        items=read('data/train.jsonl')+read('data/test.jsonl')
        self.assertEqual(len(items),len(set(r['question'].casefold() for r in items)))
    def test_scores_are_reproducible(self):
        m=json.loads((ROOT/'weights.json').read_text())
        scores=evaluate('results/multilingual.jsonl')
        for case in scores['details']: self.assertEqual(infer(case['question'],m),case['predicted'])
    def test_fixtures(self):
        dbs=worlds()
        for r in read('data/test.jsonl')+read('data/train.jsonl'):
            for db in dbs:self.assertEqual(db.run(r['answer']),db.oracle(*r['spec']))
    def test_dates(self):
        db=World(1)
        self.assertEqual(db.run(compile_sql('gross','Punjab','month')),[(52150,)])
        self.assertEqual(db.run(compile_sql('gross','Punjab','rolling')),[(152150,)])

def report(f):
    result = evaluate(f)
    print(f, result['metrics'])
    (ROOT/f).with_suffix('.report.json').write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['build','ask','score','test'], nargs='?', default='build')
    parser.add_argument('value', nargs='?', help='Question to ask or JSONL to evaluate')
    arg = parser.parse_args()
    if arg.command == 'build':
        for subdir in ('data','results'):
            (ROOT/subdir).mkdir(exist_ok=True)
        build()
        train_models()
        for model_name in ('english','word','multilingual'):
            report('results/' + model_name + '.jsonl')
    elif arg.command == 'test':
        unittest.main(argv=['querysaathi.py'])
    elif not arg.value:
        parser.error('Pass a question or a predictions file')
    elif arg.command == 'score':
        report(arg.value)
    else:
        weights = json.loads((ROOT/'weights.json').read_text(encoding='utf-8'))
        sql = infer(arg.value, weights)
        print(sql)
        print('Fixture 42:', World(42).run(sql))


if __name__ == '__main__':
    main()
