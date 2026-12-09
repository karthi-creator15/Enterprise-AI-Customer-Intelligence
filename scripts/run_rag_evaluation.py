import sys
from pathlib import Path as _P
sys.path.insert(0,str(_P(__file__).resolve().parents[1]))
import json
from app.rag.engine import RAGEngine
r=RAGEngine(); qs=json.load(open('evaluation/golden_questions.json')); rows=[]
for q in qs:
    hits=r.search(q['question']); rows.append({'question':q['question'],'retrieved':bool(hits),'top_source':hits[0]['source'] if hits else None,'score':hits[0]['score'] if hits else 0})
precision=sum(x['retrieved'] for x in rows)/len(rows); report={'questions':len(rows),'retrieval_success_rate':precision,'faithfulness':None,'note':'Faithfulness requires human/LLM judge evaluation against reference answers. No fabricated RAGAS score is reported. Install ragas and configure an evaluator to compute it.' ,'results':rows}
open('artifacts/rag_evaluation.json','w').write(json.dumps(report,indent=2)); print(json.dumps(report,indent=2))
