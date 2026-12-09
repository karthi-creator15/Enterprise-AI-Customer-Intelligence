import sys
from pathlib import Path as _P
sys.path.insert(0,str(_P(__file__).resolve().parents[1]))
from pathlib import Path
import pandas as pd, numpy as np, json
from datetime import date,timedelta
rng=np.random.default_rng(7); p=Path('data/raw'); p.mkdir(parents=True,exist_ok=True); n=600
customers=pd.DataFrame({'customer_id':[f'C{i:04}' for i in range(n)],'age':rng.integers(18,70,n),'region':rng.choice(['South','North','West','East'],n),'plan':rng.choice(['Basic','Pro','Enterprise'],n,p=[.5,.35,.15]),'tenure_months':rng.integers(1,60,n),'monthly_spend':rng.normal(1800,700,n).clip(200),'support_calls':rng.poisson(2,n),'signup_date':[(date.today()-timedelta(days=int(x))).isoformat() for x in rng.integers(30,1800,n)]})
prob=1/(1+np.exp(-(-1.7+.035*customers.support_calls-.025*customers.tenure_months+.0004*(1800-customers.monthly_spend))))
customers['churn']=rng.binomial(1,prob); customers['revenue']=(customers.monthly_spend*customers.tenure_months*rng.uniform(.8,1.2,n)).round(2); customers.to_csv(p/'customers.csv',index=False); customers.head(120).to_excel(p/'customers.xlsx',index=False)
sales=pd.DataFrame({'order_id':[f'O{i:05}' for i in range(1200)],'customer_id':rng.choice(customers.customer_id,1200),'amount':rng.gamma(3,900,1200).round(2),'status':rng.choice(['paid','refunded','pending'],1200,p=[.88,.07,.05]),'order_date':[(date.today()-timedelta(days=int(x))).isoformat() for x in rng.integers(1,700,1200)]}); sales.to_csv(p/'sales.csv',index=False)
tickets=['I was charged twice for my invoice, please refund ₹1200','The login page crashes and I cannot access my account','Please cancel my subscription before renewal','Thanks, your support team was excellent','URGENT service outage: our team cannot work','I forgot my password and need a reset','My payment failed but money was deducted','The app has a bug when exporting reports']
cats=['Billing','Technical','Account','General','Technical','Technical','Billing','Technical']; rows=[]
for i in range(500): j=int(rng.integers(len(tickets))); rows.append({'ticket_id':f'T{i:04}','text':tickets[j]+' Reference '+str(i),'category':cats[j]})
pd.DataFrame(rows).to_csv(p/'tickets.csv',index=False)
pd.DataFrame({'employee_id':[f'E{i:03}' for i in range(80)],'department':rng.choice(['Sales','Support','Engineering','HR'],80),'salary':rng.integers(25000,150000,80)}).to_json(p/'employees.json',orient='records',indent=2)
print('Generated customers, sales, tickets and employee demo datasets.')
