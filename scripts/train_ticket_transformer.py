import sys
from pathlib import Path as _P
sys.path.insert(0,str(_P(__file__).resolve().parents[1]))
"""Optional DistilBERT fine-tuning. Requires torch, transformers and datasets installed separately."""
import pandas as pd
from sklearn.model_selection import train_test_split
from datasets import Dataset
from transformers import AutoTokenizer,AutoModelForSequenceClassification,TrainingArguments,Trainer
from sklearn.metrics import accuracy_score,f1_score
df=pd.read_csv('data/raw/tickets.csv'); labels=sorted(df.category.unique()); enc={x:i for i,x in enumerate(labels)}; df['label']=df.category.map(enc)
a,b=train_test_split(df,test_size=.2,random_state=42,stratify=df.label)
tok=AutoTokenizer.from_pretrained('distilbert-base-uncased')
def prep(batch): return tok(batch['text'],truncation=True,padding='max_length',max_length=128)
train=Dataset.from_pandas(a[['text','label']]).map(prep,batched=True); test=Dataset.from_pandas(b[['text','label']]).map(prep,batched=True)
model=AutoModelForSequenceClassification.from_pretrained('distilbert-base-uncased',num_labels=len(labels))
def metrics(p):
 import numpy as np; pred=np.argmax(p.predictions,axis=1); return {'accuracy':accuracy_score(p.label_ids,pred),'macro_f1':f1_score(p.label_ids,pred,average='macro')}
args=TrainingArguments(output_dir='artifacts/distilbert',num_train_epochs=2,per_device_train_batch_size=8,per_device_eval_batch_size=8,eval_strategy='epoch',save_strategy='epoch',logging_steps=20,report_to='none')
trainer=Trainer(model=model,args=args,train_dataset=train,eval_dataset=test,compute_metrics=metrics); trainer.train(); print(trainer.evaluate()); trainer.save_model('artifacts/models/distilbert-ticket'); tok.save_pretrained('artifacts/models/distilbert-ticket'); open('artifacts/models/ticket_labels.json','w').write(__import__('json').dumps(labels))
