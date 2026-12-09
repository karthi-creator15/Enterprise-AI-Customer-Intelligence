from pydantic_settings import BaseSettings, SettingsConfigDict
class Settings(BaseSettings):
    app_name:str="Enterprise AI Customer Intelligence Platform"
    app_env:str="development"
    api_key:str="local-dev-key"
    database_url:str="sqlite:///./enterprise_ai.db"
    ollama_base_url:str="http://localhost:11434"
    ollama_model:str="llama3.2"
    ollama_embed_model:str="nomic-embed-text"
    external_api_url:str="https://jsonplaceholder.typicode.com/users"
    request_timeout_seconds:int=8
    rate_limit_per_minute:int=60
    max_agent_steps:int=15
    max_run_tokens:int=6000
    max_run_cost_usd:float=0.05
    monthly_budget_usd:float=10.0
    input_cost_per_1k_tokens_usd:float=0.0
    output_cost_per_1k_tokens_usd:float=0.0
    rag_top_k:int=5
    model_config=SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)
settings=Settings()
