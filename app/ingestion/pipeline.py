from pathlib import Path
import json, requests
import pandas as pd
class DataIngestor:
    """Loads supported tabular files and normalises records."""
    def load(self,path):
        p=Path(path); ext=p.suffix.lower()
        if ext=='.csv': return pd.read_csv(p)
        if ext in ('.xlsx','.xls'): return pd.read_excel(p)
        if ext=='.json':
            obj=json.loads(p.read_text(encoding='utf-8')); return pd.json_normalize(obj if isinstance(obj,list) else obj.get('data',obj))
        raise ValueError(f'Unsupported format: {ext}')
    def clean(self,df):
        out=df.copy().drop_duplicates()
        for c in out.select_dtypes(include='object'):
            out[c]=out[c].astype('string').str.strip().replace({'':pd.NA,'None':pd.NA,'nan':pd.NA})
            if c.lower().endswith(('_date','_at','date')):
                parsed=pd.to_datetime(out[c],errors='coerce')
                if parsed.notna().mean()>=0.7: out[c]=parsed
            else:
                numeric=pd.to_numeric(out[c],errors='coerce')
                if numeric.notna().mean()>=0.85: out[c]=numeric
        for c in out.select_dtypes(include='number'):
            out[c]=out[c].fillna(out[c].median() if out[c].notna().any() else 0)
        for c in out.select_dtypes(include=['object','string']):
            mode=out[c].mode(dropna=True)
            out[c]=out[c].fillna(mode.iloc[0] if not mode.empty else 'Unknown')
        return out
    def enrich(self,df,url,timeout=8):
        try:
            r=requests.get(url,timeout=timeout); r.raise_for_status(); payload=r.json()
            if isinstance(payload,dict): payload=payload.get('data',[payload])
            extra=pd.json_normalize(payload)
            if 'customer_id' in df and 'id' in extra:
                left=df.copy(); left['_api_join_id']=pd.to_numeric(left['customer_id'].astype(str).str.extract(r'(\d+)$')[0],errors='coerce')
                extra['_api_join_id']=pd.to_numeric(extra['id'],errors='coerce')
                merged=left.merge(extra.drop(columns=['id'],errors='ignore'),on='_api_join_id',how='left',suffixes=('','_api')).drop(columns=['_api_join_id'])
                return merged
            return df.assign(api_enrichment_records=len(extra))
        except (requests.RequestException, ValueError, TypeError) as e:
            return df.assign(enrichment_error=str(e))
    @staticmethod
    def merge(left,right,on,how='inner'): return left.merge(right,on=on,how=how,suffixes=('_left','_right'))
