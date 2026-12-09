import pandas as pd
from app.ingestion.pipeline import DataIngestor
def test_clean_removes_duplicates_and_trims():
 d=DataIngestor().clean(pd.DataFrame({'name':[' A ',' A '],'value':[1,1]})); assert len(d)==1 and d.iloc[0]['name']=='A'
def test_join_modes():
 a=pd.DataFrame({'id':[1,2]}); b=pd.DataFrame({'id':[2,3]}); ing=DataIngestor(); assert len(ing.merge(a,b,'id','inner'))==1; assert len(ing.merge(a,b,'id','left'))==2; assert len(ing.merge(a,b,'id','outer'))==3
