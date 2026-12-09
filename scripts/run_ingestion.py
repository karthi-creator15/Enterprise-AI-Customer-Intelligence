import sys, os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
from app.ingestion.pipeline import DataIngestor
from app.config import settings
from app.ingestion.eda import create_eda
base=Path('data/raw'); ing=DataIngestor()
customers=ing.clean(ing.load(base/'customers.csv'))
sales=ing.clean(ing.load(base/'sales.csv'))
employees=ing.clean(ing.load(base/'employees.json'))
enriched=ing.enrich(customers,settings.external_api_url,timeout=settings.request_timeout_seconds)
inner=ing.merge(customers,sales,on='customer_id',how='inner')
left=ing.merge(customers,sales,on='customer_id',how='left')
outer=ing.merge(customers,sales,on='customer_id',how='outer')
out=Path('data/processed'); out.mkdir(parents=True,exist_ok=True)
for name,frame in [('customers_enriched',enriched),('customer_sales_inner',inner),('customer_sales_left',left),('customer_sales_outer',outer),('employees_clean',employees)]: frame.to_csv(out/f'{name}.csv',index=False)
create_eda(customers)
print({'customers':len(customers),'sales':len(sales),'employees':len(employees),'inner_join':len(inner),'left_join':len(left),'outer_join':len(outer)})
