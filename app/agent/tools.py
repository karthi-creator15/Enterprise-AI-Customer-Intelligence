from pydantic import BaseModel,Field
from typing import Literal
class SalesQuery(BaseModel): metric:Literal['count','revenue','average_order_value']='count'
class RagQuery(BaseModel): question:str=Field(min_length=3,max_length=1000)
class PredictInput(BaseModel): text:str=Field(min_length=1,max_length=2000)
class ApiFetch(BaseModel): url:str=Field(pattern=r'^https://')
class EmailDraft(BaseModel): to:str; subject:str; body:str
class CRMUpdate(BaseModel): record_id:str; field:str; value:str
class SummaryReport(BaseModel): topic:str=Field(min_length=1,max_length=1000)
TOOL_MODELS={'query_sales_db':SalesQuery,'hybrid_rag_search':RagQuery,'ml_nlp_prediction':PredictInput,'live_external_api_fetch':ApiFetch,'draft_send_email_mock':EmailDraft,'update_crm_record_mock':CRMUpdate,'summary_report':SummaryReport}
TOOL_SCHEMAS={'query_sales_db':SalesQuery.model_json_schema(),'hybrid_rag_search':RagQuery.model_json_schema(),'ml_nlp_prediction':PredictInput.model_json_schema(),'live_external_api_fetch':ApiFetch.model_json_schema(),'draft_send_email_mock':EmailDraft.model_json_schema(),'update_crm_record_mock':CRMUpdate.model_json_schema(),'summary_report':{'type':'object','properties':{'topic':{'type':'string'}},'required':['topic']}}
