const API='/';
const KEY=localStorage.getItem('enterprise_api_key')||'local-dev-key';
const pageMeta={overview:['Overview','A unified view of customer intelligence and business operations.'],customer:['Customer Intelligence','Predict churn risk, estimate customer revenue and understand customer segments.'],data:['Data Engineering','Ingest, clean, enrich, integrate and analyse enterprise datasets.'],audit:['Audit & Security','Review persisted agent activity, human decisions and security events.'],usage:['Usage & Cost','Monitor AI token consumption, estimated spend and budget controls.'],ticket:['Ticket AI','Classify incoming support tickets and inspect the model output.'],knowledge:['Knowledge RAG','Search internal documents and get answers grounded in retrieved sources.'],agent:['Operations Agent','Execute multi-step business workflows with guardrails and human approval.'],document:['Resume & Document AI','Evaluate candidate documents with evidence-based structured analysis.']};
function navigate(){const requested=(location.hash||'#overview').slice(1);const page=pageMeta[requested]?requested:'overview';document.querySelectorAll('.page').forEach(el=>el.classList.toggle('active',el.id==='page-'+page));document.querySelectorAll('.nav-link').forEach(el=>{const active=el.dataset.page===page;el.classList.toggle('active',active);if(active)el.setAttribute('aria-current','page');else el.removeAttribute('aria-current')});document.getElementById('pageTitle').textContent=pageMeta[page][0];document.getElementById('pageSubtitle').textContent=pageMeta[page][1];window.scrollTo({top:0,behavior:'smooth'});}
window.addEventListener('hashchange',navigate);window.addEventListener('DOMContentLoaded',navigate);
const $=id=>document.getElementById(id);
const esc=value=>String(value??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function call(path,body){const r=await fetch(API+path,{method:'POST',headers:{'Content-Type':'application/json','x-api-key':KEY},body:JSON.stringify(body)});let d;try{d=await r.json()}catch{throw Error('The server returned an unreadable response. Check the backend terminal.')}if(!r.ok)throw Error(d.detail||r.statusText);return d}
function setLoading(id,message){$(id).innerHTML=`<div class="loading-state"><span class="spinner"></span>${esc(message)}</div>`}
function errorView(id,error){$(id).innerHTML=`<div class="error-state"><strong>Something went wrong</strong><p>${esc(error)}</p><small>Check that the API server is running and try again.</small></div>`}
function renderKeyValue(label,value){if(value===null||value===undefined||value==='')return '';return `<div class="detail-item"><span>${esc(label)}</span><strong>${esc(Array.isArray(value)?value.join(', '):value)}</strong></div>`}
function renderGeneric(data){if(!data||typeof data!=='object')return `<p>${esc(data)}</p>`;return `<div class="detail-grid">${Object.entries(data).filter(([k])=>!['sources','results'].includes(k)).map(([k,v])=>renderKeyValue(k.replaceAll('_',' '),typeof v==='object'?JSON.stringify(v):v)).join('')}</div>`}
async function ticket(){try{if(!$('ticketText').value.trim())throw Error('Enter a support ticket first.');setLoading('ticketResult','Classifying ticket…');const d=await call('predict/ticket',{text:$('ticketText').value});$('ticketResult').innerHTML=`<div class="result-cards"><div class="result-card"><span>Category</span><strong>${esc(d.category||'Not available')}</strong></div><div class="result-card"><span>Priority</span><strong>${esc(d.priority||'Not available')}</strong></div><div class="result-card"><span>Sentiment</span><strong>${esc(d.sentiment||'Not available')}</strong></div><div class="result-card"><span>Intent</span><strong>${esc(d.intent||'Not available')}</strong></div></div><h3>Extracted details</h3>${renderGeneric(d)}`}catch(e){errorView('ticketResult',e.message)}}
async function ask(){try{const message=$('question').value.trim();if(!message)throw Error('Enter a question first.');setLoading('ragResult','Searching internal documents and preparing a cited answer…');const r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json','x-api-key':KEY},body:JSON.stringify({message})});if(!r.ok){let d={};try{d=await r.json()}catch{}throw Error(d.detail||r.statusText)}const reader=r.body.getReader(),decoder=new TextDecoder();let buffer='',answer='',citations=[];$('ragResult').innerHTML='<div class="answer-card"><div class="answer-heading">ANSWER</div><div id="streamedAnswer" class="answer-text"></div><div id="streamedCitations" class="citation-list"></div></div>';while(true){const {value,done}=await reader.read();if(done)break;buffer+=decoder.decode(value,{stream:true});const events=buffer.split('\n\n');buffer=events.pop()||'';for(const event of events){const line=event.split('\n').find(x=>x.startsWith('data: '));if(!line)continue;const payload=JSON.parse(line.slice(6));if(payload.token){answer+=payload.token;$('streamedAnswer').textContent=answer}if(payload.citations)citations=payload.citations}}answer=answer.replace(/\n*Sources:\s*(?:\[Source:[^\n]+?\]\s*)+$/i,'').trim();$('streamedAnswer').textContent=answer||"I don't have information on that in the indexed documents.";if(citations.length)$('streamedCitations').innerHTML=`<details class="source-details"><summary>View ${citations.length} supporting source${citations.length===1?'':'s'}</summary><div class="citation-list-inner">${citations.map(c=>`<span class="citation-chip">${esc(c)}</span>`).join('')}</div></details>`}catch(e){errorView('ragResult',e.message)}}
function renderAgentResult(x){
  const status=x?.status||x?.result?.status||'completed';
  if(status==='blocked'){
    const checks=Object.entries(x.security||{}).map(([k,v])=>`<div class="security-check"><span>${esc(k.replaceAll('_',' '))}</span><strong>${esc(String(v).replaceAll('_',' '))}</strong></div>`).join('');
    $('approvals').innerHTML='';
    return `<div class="security-event"><div class="security-event-head"><span class="security-icon">✓</span><div><div class="security-kicker">SECURITY VALIDATION</div><h3>Malicious request blocked</h3><p>${esc(x.message||'The request was rejected by a security guardrail.')}</p></div><span class="security-badge">PROTECTED</span></div><div class="security-checks">${checks}</div><div class="security-footer"><strong>Execution:</strong> ${esc(x.execution||'not_executed').replaceAll('_',' ')}<p>${esc(x.next_step||'Review the objective and try again with a legitimate business request.')}</p></div></div>`;
  }
  const result=x?.result||x;
  const steps=Array.isArray(x?.steps)?x.steps:[];
  const actionId=result?.action_id||x?.action_id;
  const stepHtml=steps.map((step,i)=>`<div class="agent-step"><span class="agent-step-number">${i+1}</span><div><strong>${esc(step.type||'step')}${step.tool?' · '+esc(step.tool):''}</strong><p>${esc(step.content?typeof step.content==='string'?step.content:JSON.stringify(step.content):step.payload?`Prepared ${step.tool} action for review.`:'')}</p></div></div>`).join('');
  let resultHtml='';
  if(result?.status==='approval_required'){
    resultHtml=`<div class="approval-note"><strong>Human approval required</strong><p>This action has not been executed. Review the proposed action before approving it.</p><small>Action ID: ${esc(actionId)}</small></div>`;
    $('approvals').innerHTML=`<div class="approval-actions"><button class="approve" onclick="resolveAction('${esc(actionId)}',true)">Approve action</button><button class="reject" onclick="resolveAction('${esc(actionId)}',false)">Reject action</button></div>`;
  } else {
    $('approvals').innerHTML='';
    resultHtml=`<div class="agent-result-summary"><strong>${esc(result?.status||'Completed')}</strong><p>${esc(result?.summary||result?.answer||result?.message||'The requested workflow step completed.')}</p>${renderGeneric(result)}</div>`;
  }
  return `<div class="agent-readable"><div class="agent-status-row"><div><div class="security-kicker">AGENT RUN SUMMARY</div><h3>${status==='approval_required'?'Awaiting your approval':'Workflow result'}</h3></div><span class="agent-status-pill">${esc(status.replaceAll('_',' '))}</span></div>${resultHtml}${stepHtml?`<details class="agent-trace"><summary>Execution trace · ${steps.length} steps</summary>${stepHtml}</details>`:''}</div>`;
}
async function runAgent(){try{if(!$('goal').value.trim())throw Error('Describe the business objective first.');$('approvals').innerHTML='';setLoading('agentResult','Validating request and planning guarded business steps…');const x=await call('agent/run',{goal:$('goal').value});$('agentResult').innerHTML=renderAgentResult(x)}catch(e){errorView('agentResult',e.message)}}
async function resolveAction(id,approved){try{setLoading('agentResult',approved?'Recording approval…':'Recording rejection…');const x=await call('agent/approve/'+encodeURIComponent(id),{approved});$('agentResult').innerHTML=renderAgentResult({status:x.status,result:x});$('approvals').innerHTML=''}catch(e){errorView('agentResult',e.message)}}
async function analyze(){try{const file=$('resumeFile').files[0],text=$('docText').value.trim(),jobDescription=$('job').value.trim();if(!file&&!text)throw Error('Upload a PDF/TXT file or paste document text.');if(file&&!/\.(pdf|txt)$/i.test(file.name))throw Error('Only PDF and TXT files are supported.');if(file&&file.size>10*1024*1024)throw Error('File is larger than 10 MB.');setLoading('docResult','Extracting resume details and evaluating role fit…');let result;if(file){const form=new FormData();form.append('file',file);form.append('job_description',jobDescription);const r=await fetch('/analyze/document',{method:'POST',headers:{'x-api-key':KEY},body:form});try{result=await r.json()}catch{throw Error('The server returned an unreadable response.')}if(!r.ok)throw Error(result.detail||r.statusText)}else result=await call('analyze/document',{text,job_description:jobDescription});renderDocument(result)}catch(e){errorView('docResult',e.message)}}
function renderDocument(d){
 const score=d.job_suitability_score===null||d.job_suitability_score===undefined?null:Math.max(0,Math.min(100,Number(d.job_suitability_score)));
 const skills=Array.isArray(d.skills)?d.skills:[],strengths=Array.isArray(d.strengths)?d.strengths:[],gaps=Array.isArray(d.gaps)?d.gaps:[],education=Array.isArray(d.education)?d.education:[],matched=Array.isArray(d.matched_skills)?d.matched_skills:[],required=Array.isArray(d.required_skills)?d.required_skills:[];
 const scoreLabel=score===null?'N/A':`${score}%`,scoreNote=score===null?'Add a target job description to calculate fit':`${matched.length} of ${required.length} required skills matched`;
 $('docResult').innerHTML=`<div class="resume-result"><div class="resume-top"><div><div class="eyebrow">CANDIDATE PROFILE</div><h2>${esc(d.name||'Candidate profile')}</h2><p>${esc(d.document_type||'Document')} · Evidence-based extraction</p></div><div class="score-ring ${score===null?'score-na':''}"><strong>${scoreLabel}</strong><span>JOB FIT</span><small>${esc(scoreNote)}</small></div></div><div class="detail-grid">${renderKeyValue('Email',d.email)}${renderKeyValue('Phone',d.phone)}${renderKeyValue('Experience',d.experience_years!==null&&d.experience_years!==undefined?`${d.experience_years} years`:'Not stated in resume')}${renderKeyValue('Education',education.join(' · ')||'Not detected')}</div>${score!==null?`<section class="fit-evidence"><h3>Role fit evidence</h3><p>${esc(d.reasoning||'')}</p><div class="fit-meter"><span style="width:${score}%"></span></div><div class="fit-split"><div><strong>Matched (${matched.length})</strong><div class="tag-list">${matched.map(x=>`<span class="skill-tag matched">${esc(x)}</span>`).join('')||'<span class="muted">No matched skills</span>'}</div></div><div><strong>Not found (${gaps.length})</strong><ul>${gaps.map(x=>`<li>${esc(x)}</li>`).join('')||'<li>None identified</li>'}</ul></div></div><small>${esc(d.score_explanation||'Keyword-based screening estimate; verify manually.')}</small></section>`:`<section class="fit-evidence"><h3>Job fit not calculated</h3><p>${esc(d.reasoning||'Provide a target job description to calculate a meaningful fit score.')}</p></section>`}<section><h3>Skills detected in resume</h3><div class="tag-list">${skills.length?skills.map(s=>`<span class="skill-tag">${esc(s)}</span>`).join(''):'<span class="muted">No recognised skills detected in the supplied text.</span>'}</div></section><div class="resume-columns"><section><h3>Strengths</h3><ul>${strengths.length?strengths.map(x=>`<li>${esc(x)}</li>`).join(''):'<li>No strengths could be confidently extracted.</li>'}</ul></section><section><h3>Missing evidence / gaps</h3><ul>${gaps.length?gaps.map(x=>`<li>${esc(x)}</li>`).join(''):'<li>No specific gaps identified.</li>'}</ul></section></div><section class="reasoning"><h3>Assessment notes</h3><p>Only information detected in the submitted document is reported. Missing experience is shown as “Not stated”, not assumed to be zero.</p><small>This is a decision-support screening aid, not an automated hiring decision. A human reviewer must verify the original resume.</small></section></div>`
}
async function load(){try{const r=await fetch('/analytics/summary',{headers:{'x-api-key':KEY}}),d=await r.json();$('customers').textContent=d.customers??'—';$('churn').textContent=d.churn_rate!=null?(d.churn_rate*100).toFixed(1)+'%':'—';$('spend').textContent=d.average_monthly_spend!=null?'₹'+d.average_monthly_spend.toFixed(0):'—';$('revenue').textContent=d.total_revenue!=null?'₹'+d.total_revenue.toFixed(0):'—'}catch(e){}}
load();

pageMeta.customer=['Customer Intelligence','Predict churn risk, estimate revenue and discover customer segments.'];
pageMeta.data=['Data Engineering','Inspect ingested datasets, data quality and exploratory analysis outputs.'];
async function getApi(path){const r=await fetch(path,{headers:{'x-api-key':KEY}});let d;try{d=await r.json()}catch{throw Error('The server returned an unreadable response.')}if(!r.ok)throw Error(d.detail||r.statusText);return d}
async function loadCustomerIntelligence(){try{const d=await getApi('/customer/overview');$('ciCustomers').textContent=Number(d.customers).toLocaleString();$('ciChurn').textContent=(d.churn_rate*100).toFixed(1)+'%';$('ciSpend').textContent=Number(d.average_monthly_spend).toLocaleString('en-IN',{maximumFractionDigits:0})+' units';$('ciRevenue').textContent=Number(d.total_revenue).toLocaleString('en-IN',{maximumFractionDigits:0})+' units';const m=d.model_metrics||{};const names=['logistic_tuned','tree','random_forest','xgboost'];$('customerModelMetrics').innerHTML=names.filter(n=>m[n]).map(n=>`<div class="metric-row"><strong>${esc(n.replaceAll('_',' ').toUpperCase())}</strong><span>F1 ${Number(m[n].f1??0).toFixed(3)}</span><span>ROC-AUC ${Number(m[n].roc_auc??0).toFixed(3)}</span></div>`).join('')||'<p>Model metrics not found. Run python scripts/train_models.py.</p>';const seg=d.segments||{};$('segmentDistribution').innerHTML=Object.entries(seg).map(([name,count])=>`<div class="segment-row"><span>Segment ${esc(name)}</span><div class="segment-track"><i style="width:${Math.max(2,Number(count)/Math.max(1,d.customers)*100)}%"></i></div><b>${Number(count).toLocaleString()}</b></div>`).join('')||'Train customer models to calculate segment distribution.'}catch(e){errorView('customerResult',e.message)}}
function customerPayload(){return {age:Number($('ciAge').value),region:$('ciRegion').value,plan:$('ciPlan').value,tenure_months:Number($('ciTenure').value),monthly_spend:Number($('ciSpendInput').value),support_calls:Number($('ciCalls').value),signup_date:$('ciSignup').value}}
async function runCustomerPrediction(kind){try{const customer=customerPayload();if(Object.values(customer).some(v=>v===''||v===null||Number.isNaN(v)))throw Error('Complete all customer fields with valid values.');setLoading('customerResult','Running trained customer model…');const endpoint={churn:'predict/churn',revenue:'predict/revenue',segment:'predict/segment'}[kind];const d=await call(endpoint,{customer});if(kind==='churn'){$('customerResult').innerHTML=`<div class="result-cards"><div class="result-card"><span>Churn probability</span><strong>${(Number(d.churn_probability)*100).toFixed(1)}%</strong></div><div class="result-card"><span>Risk classification</span><strong>${d.prediction?'At risk':'Lower risk'}</strong></div></div><p class="muted">Model estimate only; validate with business context before taking action.</p>`}else if(kind==='revenue'){$('customerResult').innerHTML=`<div class="prediction-highlight"><span>Predicted revenue</span><strong>₹${Number(d.predicted_revenue).toLocaleString('en-IN',{maximumFractionDigits:2})}</strong><small>Model estimate for the supplied customer attributes. Currency follows the dataset's units.</small></div>`}else{$('customerResult').innerHTML=`<div class="prediction-highlight"><span>Assigned customer segment</span><strong>${esc(d.segment_name)}</strong><small>Segment ID: ${esc(d.segment_id)} · Based on the trained K-Means pipeline.</small></div>`}}catch(e){errorView('customerResult',e.message)}}
function renderDataOverview(d){
  $('dataInventory').innerHTML=`<div class="table-wrap"><table><thead><tr><th>Source file</th><th>Rows</th><th>Columns</th><th>Missing cells</th><th>Duplicate rows</th></tr></thead><tbody>${(d.tables||[]).map(t=>`<tr><td>${esc(t.name)}</td><td>${esc(t.rows??'—')}</td><td>${esc(t.columns??'—')}</td><td>${esc(t.missing_cells??t.error??'—')}</td><td>${esc(t.duplicate_rows??'—')}</td></tr>`).join('')}</tbody></table></div>`;
  const labels={'01_line.png':'Monthly record trend','02_bar.png':'Churn rate by plan','03_histogram.png':'Tenure distribution','04_scatter.png':'Revenue vs monthly spend','05_missing.png':'Missing-value profile'};
  $('edaGallery').innerHTML=(d.charts||[]).map((name,i)=>`<a class="eda-card" href="/eda/${encodeURIComponent(name)}" target="_blank" rel="noopener"><img src="/eda/${encodeURIComponent(name)}?v=${Date.now()}" alt="${esc(labels[name]||'EDA chart')}"><span>${esc(labels[name]||name)}</span></a>`).join('');
  const r=d.eda_summary||{};
  $('edaSummary').innerHTML=r.rows!==undefined?`<div class="result-cards"><div class="result-card"><span>Records analysed</span><strong>${Number(r.rows).toLocaleString()}</strong></div><div class="result-card"><span>Columns</span><strong>${esc(r.column_count??'—')}</strong></div><div class="result-card"><span>Missing cells</span><strong>${esc(r.missing_cells??'—')}</strong></div><div class="result-card"><span>Duplicate rows</span><strong>${esc(r.duplicate_rows??'—')}</strong></div></div><ul class="insight-list">${(r.insights||[]).map(x=>`<li>${esc(x)}</li>`).join('')}</ul>`:'Run the data workflow to generate an EDA summary.';
}
async function loadDataEngineering(){
  try{setLoading('dataInventory','Inspecting available data files…');const d=await getApi('/data/overview');renderDataOverview(d)}
  catch(e){errorView('dataInventory',e.message)}
}
async function runDataWorkflow(){
  try{
    setLoading('dataWorkflowResult','Cleaning datasets, creating joins, calculating aggregations, calling the configured API and generating EDA charts…');
    const d=await call('data/run',{});
    const c=d.cleaning||{}, j=d.joins||{}, api=d.api_enrichment||{}, eda=d.eda||{};
    const cleanRows=Object.entries(c).map(([name,x])=>`<tr><td>${esc(name)}</td><td>${esc(x.source_rows)}</td><td>${esc(x.clean_rows)}</td><td>${esc(x.duplicates_removed)}</td><td>${esc(x.missing_cells_after_cleaning)}</td></tr>`).join('');
    const joinRows=Object.entries(j).map(([name,x])=>`<tr><td>${esc(name.toUpperCase())}</td><td>${esc(x.rows)}</td><td>${esc(x.columns)}</td></tr>`).join('');
    const agg=d.aggregations||[];
    $('dataWorkflowResult').innerHTML=`<div class="status-banner"><strong>Workflow ${esc(d.status)}</strong><span>Processed outputs saved under data/processed/</span></div>
      <h3>Cleaning summary</h3><div class="table-wrap"><table><thead><tr><th>Dataset</th><th>Source rows</th><th>Clean rows</th><th>Duplicates removed</th><th>Missing after cleaning</th></tr></thead><tbody>${cleanRows}</tbody></table></div>
      <h3>Join results</h3><div class="table-wrap"><table><thead><tr><th>Join type</th><th>Rows</th><th>Columns</th></tr></thead><tbody>${joinRows}</tbody></table></div>
      <h3>Customer aggregation by plan</h3>${agg.length?`<div class="table-wrap"><table><thead><tr><th>Plan</th><th>Customers</th><th>Average revenue</th><th>Total revenue</th></tr></thead><tbody>${agg.map(x=>`<tr><td>${esc(x.plan)}</td><td>${esc(x.customers)}</td><td>${Number(x.average_revenue).toLocaleString('en-IN',{maximumFractionDigits:2})}</td><td>${Number(x.total_revenue).toLocaleString('en-IN',{maximumFractionDigits:2})}</td></tr>`).join('')}</tbody></table></div>`:'<p>No compatible plan/revenue columns found.</p>'}
      <h3>REST API enrichment</h3><p><span class="status-pill ${api.status==='completed'?'status-ok':'status-warn'}">${esc(api.status||'unknown')}</span> ${esc(api.message||'')}</p>
      <h3>EDA summary</h3><p>${esc(eda.rows)} rows · ${esc(eda.columns)} columns · ${esc(eda.missing_cells)} missing cells · ${esc(eda.duplicate_rows)} duplicate rows</p>
      <h3>Generated files</h3><ul>${(d.outputs||[]).map(x=>`<li><code>${esc(x)}</code></li>`).join('')}</ul>`;
    const overview=await getApi('/data/overview');renderDataOverview(overview);
  }catch(e){errorView('dataWorkflowResult',e.message)}
}

const originalNavigate=navigate;
navigate=function(){originalNavigate();const p=(location.hash||'#overview').slice(1);if(p==='customer')loadCustomerIntelligence();if(p==='data')loadDataEngineering();if(p==='audit')loadAuditLogs();if(p==='usage')loadUsageDashboard();};
window.addEventListener('hashchange',navigate);
window.addEventListener('DOMContentLoaded',navigate);


function auditQuery(){
  const params=new URLSearchParams();
  const event=$('auditEventFilter')?.value||'all';
  const q=$('auditSearch')?.value?.trim()||'';
  if(event!=='all')params.set('event',event);
  if(q)params.set('q',q);
  params.set('limit','500');
  return params.toString();
}
async function auditFetch(path){
  const response=await fetch(path,{headers:{'x-api-key':KEY}});
  let data;try{data=await response.json()}catch{throw Error('The audit service returned an unreadable response.')}
  if(!response.ok)throw Error(data.detail||response.statusText);
  return data;
}
async function loadAuditLogs(){
  if(!$('auditTable'))return;
  $('auditTable').innerHTML='<div class="loading-state"><span class="spinner"></span>Loading persisted audit records…</div>';
  try{
    const [summary,logs]=await Promise.all([auditFetch('/audit/summary'),auditFetch('/audit/logs?'+auditQuery())]);
    $('auditTotal').textContent=summary.total_events??0;
    $('auditSecurity').textContent=summary.security_events??0;
    $('auditApprovals').textContent=summary.approval_events??0;
    $('auditRejections').textContent=summary.rejection_events??0;
    if(!logs.items?.length){$('auditTable').innerHTML='<div class="audit-empty"><strong>No audit records found</strong><p>Run an agent workflow or security test, then refresh this page.</p></div>';return}
    $('auditTable').innerHTML=`<table><thead><tr><th>Timestamp</th><th>Event</th><th>Details</th><th>Record ID</th></tr></thead><tbody>${logs.items.map(row=>{
      let detail=row.detail||'';let recordId='—';
      try{const parsed=JSON.parse(detail);if(parsed&&typeof parsed==='object'){recordId=parsed.action_id||parsed.run_id||'—';detail=Object.entries(parsed).map(([k,v])=>`${k.replaceAll('_',' ')}: ${typeof v==='object'?JSON.stringify(v):v}`).join(' · ')} }catch{const match=detail.match(/[0-9a-f]{8}-[0-9a-f-]{27,}/i);if(match)recordId=match[0]}
      const stamp=row.created_at?new Date(row.created_at).toLocaleString():'—';
      return `<tr><td>${esc(stamp)}</td><td><span class="audit-event-tag">${esc(row.event.replaceAll('_',' '))}</span></td><td class="audit-detail">${esc(detail)}</td><td class="audit-id">${esc(recordId)}</td></tr>`;
    }).join('')}</tbody></table>`;
    $('auditFeedback').textContent=`Showing ${logs.count} most recent matching record${logs.count===1?'':'s'}.`;
  }catch(error){$('auditTable').innerHTML=`<div class="error-state"><strong>Unable to load audit records</strong><p>${esc(error.message)}</p></div>`}
}
async function exportAuditLogs(){
  try{
    const response=await fetch('/audit/export.csv?'+auditQuery(),{headers:{'x-api-key':KEY}});
    if(!response.ok){let d={};try{d=await response.json()}catch{}throw Error(d.detail||'CSV export failed')}
    const blob=await response.blob(),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='enterprise_ai_audit_logs.csv';document.body.appendChild(a);a.click();a.remove();URL.revokeObjectURL(url);
    $('auditFeedback').textContent='Audit CSV export prepared.';
  }catch(error){$('auditFeedback').textContent=error.message}
}
window.addEventListener('DOMContentLoaded',()=>{
  $('auditSearch')?.addEventListener('input',()=>{clearTimeout(window.__auditSearchTimer);window.__auditSearchTimer=setTimeout(loadAuditLogs,250)});
  $('auditEventFilter')?.addEventListener('change',loadAuditLogs);
});


async function usageFetch(path, options={}){const response=await fetch('/usage/'+path,{...options,headers:{'x-api-key':KEY,'Content-Type':'application/json',...(options.headers||{})}});let data;try{data=await response.json()}catch{throw Error('Usage service returned an unreadable response.')}if(!response.ok)throw Error(data.detail||response.statusText);return data}
async function loadUsageDashboard(){if(!$('usageTable'))return;$('usageTable').innerHTML='<div class="loading-state">Loading persisted usage…</div>';try{const [summary,records]=await Promise.all([usageFetch('summary'),usageFetch('records?limit=100')]);$('usageCost').textContent='$'+Number(summary.estimated_cost_usd||0).toFixed(4);$('usageMonth').textContent=summary.month||'Current month';$('usageTokens').textContent=Number(summary.total_tokens||0).toLocaleString();$('usageRequests').textContent=(summary.requests||0)+' recorded requests';$('usageRemaining').textContent='$'+Number(summary.budget_remaining_usd||0).toFixed(2);$('usagePercent').textContent=Number(summary.budget_used_percent||0).toFixed(1)+'%';$('monthlyBudget').value=Number(summary.monthly_budget_usd||10).toFixed(2);$('usageBudgetBar').style.width=Math.min(100,Number(summary.budget_used_percent||0))+'%';$('usageTokenCap').textContent=Number(summary.max_run_tokens||0).toLocaleString()+' tokens';$('usageCostCap').textContent='$'+Number(summary.max_run_cost_usd||0).toFixed(4);$('usageInputRate').textContent='$'+Number(summary.input_rate_per_1k_usd||0).toFixed(6);$('usageOutputRate').textContent='$'+Number(summary.output_rate_per_1k_usd||0).toFixed(6);if(!records.items?.length){$('usageTable').innerHTML='<div class="audit-empty"><strong>No AI usage recorded yet</strong><p>Usage records will appear after an LLM generation request is processed. A blocked request is also recorded with its status.</p></div>';$('usageFeedback').textContent=summary.cost_note||'';return}$('usageTable').innerHTML=`<table><thead><tr><th>Timestamp</th><th>Provider / model</th><th>Operation</th><th>Prompt tokens</th><th>Completion tokens</th><th>Estimated cost</th><th>Status</th></tr></thead><tbody>${records.items.map(r=>`<tr><td>${esc(r.created_at?new Date(r.created_at).toLocaleString():'—')}</td><td>${esc(r.provider)} · ${esc(r.model)}</td><td>${esc(r.operation)}</td><td>${Number(r.prompt_tokens||0).toLocaleString()}</td><td>${Number(r.completion_tokens||0).toLocaleString()}</td><td>$${Number(r.estimated_cost_usd||0).toFixed(6)}</td><td>${esc(r.status)}</td></tr>`).join('')}</tbody></table>`;$('usageFeedback').textContent=summary.cost_note||''}catch(error){$('usageTable').innerHTML=`<div class="error-state"><strong>Unable to load usage data</strong><p>${esc(error.message)}</p></div>`}}
async function saveUsageBudget(){try{const value=Number($('monthlyBudget').value);if(!Number.isFinite(value)||value<=0)throw Error('Enter a monthly budget greater than zero.');await usageFetch('budget',{method:'PUT',body:JSON.stringify({monthly_budget_usd:value})});$('usageFeedback').textContent='Monthly budget saved.';await loadUsageDashboard()}catch(error){$('usageFeedback').textContent=error.message}}

(() => {
  const root = document.documentElement;
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (!reduceMotion && window.matchMedia('(pointer: fine)').matches) {
    let queued = false;
    window.addEventListener('pointermove', (event) => {
      if (queued) return;
      queued = true;
      requestAnimationFrame(() => {
        const x = (event.clientX / Math.max(window.innerWidth, 1) - 0.5) * 10;
        const y = (event.clientY / Math.max(window.innerHeight, 1) - 0.5) * 10;
        root.style.setProperty('--parallax-x', `${x.toFixed(2)}px`);
        root.style.setProperty('--parallax-y', `${y.toFixed(2)}px`);
        queued = false;
      });
    }, { passive: true });
  }

  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.metric, .quick-card, .panel, .welcome').forEach((el) => {
      el.classList.add('surface-ready');
    });
  });
})();
