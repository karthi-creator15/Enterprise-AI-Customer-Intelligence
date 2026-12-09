from pathlib import Path
import numpy as np, pandas as pd, joblib
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder,StandardScaler
from sklearn.ensemble import RandomForestClassifier,RandomForestRegressor
from sklearn.linear_model import LogisticRegression,LinearRegression,Ridge,Lasso
from sklearn.tree import DecisionTreeClassifier
from sklearn.cluster import KMeans
from sklearn.model_selection import train_test_split,GridSearchCV,StratifiedKFold
from sklearn.metrics import f1_score,roc_auc_score,confusion_matrix,mean_absolute_error
ART=Path('artifacts/models'); ART.mkdir(parents=True,exist_ok=True)
def features(df):
    x=df.copy()
    if 'signup_date' in x: x['signup_date']=pd.to_datetime(x.signup_date,errors='coerce'); x['signup_year']=x.signup_date.dt.year; x['signup_month']=x.signup_date.dt.month; x=x.drop(columns=['signup_date'])
    if {'monthly_spend','tenure_months'}<=set(x): x['spend_tenure_interaction']=x.monthly_spend*x.tenure_months
    if 'monthly_spend' in x: x['log_spend']=np.log1p(x.monthly_spend.clip(lower=0))
    return x
def build_preprocessor(X):
    nums=X.select_dtypes(include='number').columns.tolist(); cats=X.select_dtypes(exclude='number').columns.tolist()
    return ColumnTransformer([('num',Pipeline([('imputer',SimpleImputer(strategy='median')),('scale',StandardScaler())]),nums),('cat',Pipeline([('imputer',SimpleImputer(strategy='most_frequent')),('onehot',OneHotEncoder(handle_unknown='ignore'))]),cats)])
def train_customer_models(df):
    from sklearn.linear_model import LinearRegression, Ridge, Lasso
    from sklearn.metrics import accuracy_score
    d=features(df)
    y=d.pop('churn')
    # Exclude revenue from churn predictors: it is a target-derived field and would leak information.
    X=d.drop(columns=['customer_id','revenue'],errors='ignore')
    Xtr,Xte,ytr,yte=train_test_split(X,y,test_size=.2,random_state=42,stratify=y)
    tuned=GridSearchCV(Pipeline([('preprocess',build_preprocessor(Xtr)),('model',LogisticRegression(max_iter=1500,class_weight='balanced'))]),{'model__C':[0.1,1.0,5.0]},cv=StratifiedKFold(n_splits=3,shuffle=True,random_state=42),scoring='f1',n_jobs=-1)
    tuned.fit(Xtr,ytr)
    candidates={'logistic_tuned':tuned.best_estimator_,'tree':DecisionTreeClassifier(max_depth=5,class_weight='balanced',random_state=42),'random_forest':RandomForestClassifier(n_estimators=160,class_weight='balanced',random_state=42)}
    try:
        from xgboost import XGBClassifier
        candidates['xgboost']=XGBClassifier(n_estimators=100,max_depth=3,learning_rate=.05,eval_metric='logloss',random_state=42)
    except ImportError: pass
    results={'logistic_tuning':{'best_params':tuned.best_params_,'cv_macro_f1':float(tuned.best_score_)}}; best=None; bestf=-1
    for name,model in candidates.items():
        pipe=model if name=='logistic_tuned' else Pipeline([('preprocess',build_preprocessor(Xtr)),('model',model)])
        if name!='logistic_tuned': pipe.fit(Xtr,ytr)
        pred=pipe.predict(Xte); proba=pipe.predict_proba(Xte)[:,1]
        score=f1_score(yte,pred); results[name]={'accuracy':float(accuracy_score(yte,pred)),'f1':float(score),'roc_auc':float(roc_auc_score(yte,proba)),'confusion_matrix':confusion_matrix(yte,pred).tolist()}
        if score>bestf: best,bestf=pipe,score
    joblib.dump(best,ART/'churn_pipeline.joblib')
    # Revenue models are compared on the same held-out split; preprocessing is fitted only on training rows.
    rev=features(df.drop(columns=['churn']))
    yr=rev.pop('revenue'); rev=rev.drop(columns=['customer_id'],errors='ignore')
    a,b,c,e=train_test_split(rev,yr,test_size=.2,random_state=42)
    results['revenue_models']={}
    best_rev=None; best_mae=float('inf')
    for name,est in {'linear':LinearRegression(),'ridge':Ridge(),'lasso':Lasso(max_iter=5000)}.items():
        rp=Pipeline([('preprocess',build_preprocessor(a)),('model',est)]); rp.fit(a,c); pred=rp.predict(b); mae=float(mean_absolute_error(e,pred))
        results['revenue_models'][name]={'mae':mae}
        if mae<best_mae: best_rev,best_mae=rp,mae
    joblib.dump(best_rev,ART/'revenue_pipeline.joblib')
    # K-means diagnostics: inertia (elbow) and silhouette for k=2..5.
    from sklearn.metrics import silhouette_score
    segment_preprocessor=build_preprocessor(X); z=segment_preprocessor.fit_transform(X); elbow={}; silhouettes={}
    for k in range(2, min(6,len(X))):
        km=KMeans(n_clusters=k,random_state=42,n_init=10).fit(z); elbow[str(k)]=float(km.inertia_); silhouettes[str(k)]=float(silhouette_score(z,km.labels_))
    best_k=max(silhouettes,key=silhouettes.get); km=KMeans(n_clusters=int(best_k),random_state=42,n_init=10).fit(z)
    joblib.dump(Pipeline([('preprocess',segment_preprocessor),('model',km)]),ART/'customer_segments.joblib'); results['segmentation']={'selected_k':int(best_k),'elbow_inertia':elbow,'silhouette_scores':silhouettes}
    (ART/'training_metrics.json').write_text(__import__('json').dumps(results,indent=2))
    return results

def predict_churn(payload):
    p=ART/'churn_pipeline.joblib'
    if not p.exists(): raise RuntimeError('Train models first: python scripts/train_models.py')
    model=joblib.load(p); row=features(pd.DataFrame([payload])).drop(columns=['customer_id','churn','revenue'],errors='ignore'); prob=float(model.predict_proba(row)[0,1]); return {'churn_probability':prob,'prediction':int(prob>=.5)}

def predict_revenue(payload):
    p=ART/'revenue_pipeline.joblib'
    if not p.exists(): raise RuntimeError('Train models first: python scripts/train_models.py')
    model=joblib.load(p)
    row=features(pd.DataFrame([payload])).drop(columns=['customer_id','churn','revenue'],errors='ignore')
    return {'predicted_revenue':float(max(0,model.predict(row)[0])),'currency':'dataset_currency'}

def predict_segment(payload):
    p=ART/'customer_segments.joblib'
    if not p.exists(): raise RuntimeError('Train models first: python scripts/train_models.py')
    model=joblib.load(p)
    row=features(pd.DataFrame([payload])).drop(columns=['customer_id','churn','revenue'],errors='ignore')
    label=int(model.predict(row)[0])
    return {'segment_id':label,'segment_name':f'Customer Segment {label+1}'}
