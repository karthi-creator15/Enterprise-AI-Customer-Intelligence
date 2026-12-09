import sys
from pathlib import Path as _P
sys.path.insert(0,str(_P(__file__).resolve().parents[1]))
import pandas as pd
from app.ingestion.eda import create_eda
df=pd.read_csv('data/raw/customers.csv'); print(create_eda(df))
