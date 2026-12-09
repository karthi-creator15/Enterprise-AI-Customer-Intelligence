from pathlib import Path
import re, joblib
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report
ART=Path('artifacts/models'); ART.mkdir(parents=True,exist_ok=True)
def entities(text):
    return {'emails':re.findall(r'[\w.+-]+@[\w-]+\.[\w.-]+',text),'dates':re.findall(r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b',text),'money':re.findall(r'(?:₹|\$)\s?\d+(?:,\d{3})*(?:\.\d{2})?',text),'names':[]}
def infer_rules(text):
    t=text.lower(); category='General'; intent='information'; priority='Medium'; sentiment='Neutral'
    if any(w in t for w in ['refund','charged','invoice','payment','billing']): category='Billing'; intent='refund_or_payment'
    elif any(w in t for w in ['login','password','error','crash','bug','technical']): category='Technical'; intent='troubleshooting'
    elif any(w in t for w in ['cancel','subscription','renew']): category='Account'; intent='subscription_change'
    if any(w in t for w in ['urgent','immediately','blocked','cannot work','outage']): priority='High'
    if any(w in t for w in ['angry','terrible','frustrated','unacceptable']): sentiment='Negative'
    elif any(w in t for w in ['thanks','great','excellent','happy']): sentiment='Positive'
    return {'category':category,'priority':priority,'sentiment':sentiment,'intent':intent,'entities':entities(text)}
def train_ticket_baseline(df):
    Xtr,Xte,ytr,yte=train_test_split(df.text,df.category,test_size=.2,random_state=42,stratify=df.category); p=Pipeline([('tfidf',TfidfVectorizer(ngram_range=(1,2),max_features=12000)),('clf',LogisticRegression(max_iter=1000))]); p.fit(Xtr,ytr); joblib.dump(p,ART/'ticket_tfidf.joblib'); return classification_report(yte,p.predict(Xte),output_dict=True)
def predict_ticket(text):
    out=infer_rules(text); p=ART/'ticket_tfidf.joblib'
    if p.exists():
        model=joblib.load(p); out['category']=str(model.predict([text])[0]); out['category_confidence']=float(max(model.predict_proba([text])[0]))
    else: out['category_confidence']=0.55
    return out
