import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
from app.ml.tickets import entities
texts=pd.read_csv('data/raw/tickets.csv').text.astype(str).tolist()
try:
    from gensim.models import Word2Vec
    tokens=[x.lower().split() for x in texts]
    model=Word2Vec(sentences=tokens,vector_size=50,window=5,min_count=1,workers=2,epochs=30)
    Path('artifacts/models').mkdir(parents=True,exist_ok=True); model.save('artifacts/models/ticket_word2vec.model')
    print('Word2Vec saved; sample vocabulary:',model.wv.index_to_key[:20])
except ImportError:
    print('Install requirements-optional.txt to run Word2Vec exploration.')
import os
p=os.getenv('GLOVE_PATH')
if p and Path(p).exists():
    with open(p,encoding='utf-8') as f: print('GloVe vector file available; first vector row:',f.readline()[:160])
else: print('Set GLOVE_PATH to a downloaded GloVe text embedding file for GloVe exploration.')
