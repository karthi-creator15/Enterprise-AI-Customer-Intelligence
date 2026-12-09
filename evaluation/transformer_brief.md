# Transformer architecture brief

Self-attention projects tokens into queries, keys and values; scaled dot-product attention weights value vectors according to query-key similarity. Multi-head attention learns multiple relationship subspaces, while positional information provides token order. DistilBERT is an encoder model suited to classification; GPT-style models are decoder-only and generate autoregressively.

Token limits bound the prompt/context available to the model. Long documents must be chunked and relevant sections retrieved. LLM outputs can hallucinate, omit details or be influenced by malicious document text. Mitigations in this project include bounded context, untrusted-context instructions, Pydantic/schema validation, citations, unknown-answer fallback, PII redaction and human approval for writes.

The project includes a TF-IDF + Logistic Regression baseline and a custom PyTorch Dataset/DataLoader classifier. DistilBERT fine-tuning is provided as an optional reproducible script and must be evaluated on the same held-out data; performance superiority is an empirical acceptance test, not assumed.
