import sys
from pathlib import Path as _P
sys.path.insert(0,str(_P(__file__).resolve().parents[1]))
import pandas as pd
from app.ml.customer import train_customer_models
from app.ml.tickets import train_ticket_baseline
from app.ml.torch_ticket import train_torch_checkpoint
d=pd.read_csv('data/raw/customers.csv'); print('Customer models:',train_customer_models(d))
t=pd.read_csv('data/raw/tickets.csv'); print('Ticket TF-IDF report:',train_ticket_baseline(t))
try: print('PyTorch checkpoint:',train_torch_checkpoint(t.text.tolist(),t.category.tolist()))
except ImportError: print('PyTorch not installed; optional torch checkpoint skipped. Install torch to enable.')
