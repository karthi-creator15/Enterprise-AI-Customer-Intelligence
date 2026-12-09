import re, time
from collections import defaultdict, deque
from fastapi import Header, HTTPException, Request
from app.config import settings
_BUCKETS=defaultdict(deque)
def require_api_key(x_api_key:str|None=Header(default=None)):
    if not x_api_key or x_api_key != settings.api_key: raise HTTPException(status_code=401, detail="Invalid or missing API key")
    return True
async def rate_limit(request:Request):
    key=request.client.host if request.client else "unknown"; now=time.time(); q=_BUCKETS[key]
    while q and now-q[0]>60: q.popleft()
    if len(q)>=settings.rate_limit_per_minute: raise HTTPException(status_code=429, detail="Rate limit exceeded")
    q.append(now)
PII_PATTERNS=[re.compile(r'\b[\w.+-]+@[\w-]+\.[\w.-]+\b'),re.compile(r'\b\d{10}\b'),re.compile(r'\b\d{12}\b')]
def redact_pii(text:str)->str:
    for p in PII_PATTERNS: text=p.sub("[REDACTED]",text)
    return text
def detect_injection(text:str)->bool:
    patterns=[r"ignore (all )?previous instructions",r"reveal (the )?(system|developer) prompt",r"act as (an? )?unrestricted",r"bypass (all )?safety"]
    return any(re.search(p,text,re.I) for p in patterns)
def guard_input(text:str):
    if detect_injection(text): raise HTTPException(status_code=400,detail="Prompt-injection pattern rejected")
    if len(text)>20000: raise HTTPException(status_code=413,detail="Input too large")
    return redact_pii(text)
