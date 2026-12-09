import json
import re
from app.llm import ollama_generate
from app.security import redact_pii

SCHEMA_KEYS = {
    'document_type', 'name', 'email', 'phone', 'skills', 'experience_years',
    'education', 'job_suitability_score', 'strengths', 'gaps', 'reasoning',
    'matched_skills', 'required_skills', 'score_status'
}
SKILLS = [
    'python', 'java', 'sql', 'javascript', 'typescript', 'html', 'css', 'react',
    'fastapi', 'flask', 'django', 'spring boot', 'machine learning', 'deep learning',
    'pytorch', 'tensorflow', 'scikit-learn', 'pandas', 'numpy', 'matplotlib',
    'natural language processing', 'nlp', 'llm', 'generative ai', 'ollama',
    'postgresql', 'mysql', 'mongodb', 'docker', 'kubernetes', 'git', 'github',
    'rest api', 'aws', 'azure', 'power bi', 'excel', 'transformers', 'hugging face',
    'langchain', 'rag', 'llms', 'genai', 'retrieval augmented generation', 'vector database', 'vector databases',
    'vector search', 'prompt engineering', 'generative ai', 'mlops', 'fastapi'
]

ROLE_PROFILES = {
    'ai/ml engineer': ['python', 'machine learning', 'deep learning', 'natural language processing', 'llm', 'generative ai', 'pytorch', 'tensorflow', 'scikit-learn', 'sql', 'rest api', 'langchain', 'rag', 'vector database', 'transformers'],
    'ai engineer': ['python', 'machine learning', 'llm', 'generative ai', 'prompt engineering', 'rag', 'vector database', 'rest api'],
    'machine learning engineer': ['python', 'machine learning', 'deep learning', 'pytorch', 'tensorflow', 'scikit-learn', 'sql'],
    'data scientist': ['python', 'sql', 'pandas', 'numpy', 'machine learning', 'scikit-learn', 'matplotlib'],
    'java full stack developer': ['java', 'spring boot', 'sql', 'javascript', 'html', 'css', 'react', 'rest api']
}
SKILL_ALIASES = {
    'ml': 'machine learning', 'ai': 'artificial intelligence', 'gen ai': 'generative ai',
    'genai': 'generative ai', 'nlp': 'natural language processing', 'llms': 'llm',
    'vector db': 'vector database', 'vector databases': 'vector database',
    'retrieval augmented generation': 'rag', 'huggingface': 'hugging face'
}

def _normalise_skill(value):
    value = re.sub(r'\s+', ' ', value.lower()).strip()
    return SKILL_ALIASES.get(value, value)

def _job_requirements(job_description):
    jd = (job_description or '').lower()
    required = {_normalise_skill(skill) for skill in SKILLS
                if re.search(r'(?<![a-z0-9])' + re.escape(skill) + r'(?![a-z0-9])', jd)}
    for role, profile in ROLE_PROFILES.items():
        if role in jd:
            required.update(_normalise_skill(x) for x in profile)
    # Common shorthand and role phrases not covered by literal skill matching.
    if re.search(r'\b(ai|artificial intelligence)\s*/\s*(ml|machine learning)\b', jd):
        required.update(ROLE_PROFILES['ai/ml engineer'])
    return sorted(required)



def _unique(items):
    out, seen = [], set()
    for item in items:
        value = re.sub(r'\s+', ' ', str(item)).strip(' ,;|')
        if value and value.lower() not in seen:
            out.append(value); seen.add(value.lower())
    return out


def _extract(text, job_description=''):
    clean = text.replace('\x00', ' ')
    low = clean.lower()
    email = next(iter(re.findall(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+', clean)), None)
    phone_match = re.search(r'(?<!\d)(?:\+?\d{1,3}[\s-]?)?(?:\d[\s-]?){9,12}(?!\d)', clean)
    skills = [s for s in SKILLS if re.search(r'(?<![a-z0-9])' + re.escape(s) + r'(?![a-z0-9])', low)]
    education = _unique(re.findall(r'(?im)^.{0,100}(?:B\.?Tech|B\.?E\.?|M\.?Tech|M\.?E\.?|Bachelor|Master|BSc|MSc|Ph\.?D|Diploma|\bMBA\b).{0,150}$', clean))
    years = [int(x) for x in re.findall(r'(\d{1,2})\+?\s+years?\s+(?:of\s+)?experience', low)]
    # Common resume heading format: first non-empty line containing a person's name.
    lines = [re.sub(r'\s+', ' ', x).strip(' |,-') for x in clean.splitlines() if x.strip()]
    name = None
    for line in lines[:8]:
        if len(line) <= 55 and re.fullmatch(r'[A-Za-z][A-Za-z .\'-]{2,}', line) and not any(w in line.lower() for w in ('resume', 'curriculum vitae', 'profile', 'education')):
            name = line; break
    doc_type = 'resume' if any(w in low for w in ('education', 'experience', 'skills', 'certification', 'resume')) else 'evaluation'
    required = _job_requirements(job_description)
    candidate_skills = {_normalise_skill(x) for x in skills}
    matched = [x for x in required if x in candidate_skills]
    missing = [x for x in required if x not in candidate_skills]
    score = round(100 * len(matched) / len(required)) if required else None
    strengths = [x for x in skills if _normalise_skill(x) in set(matched)][:8] or skills[:8]
    gaps = [f"Not explicitly found: {x}" for x in missing[:10]]
    if not skills: gaps.append('No recognised technical skills were detected in the supplied text.')
    reasoning = (f"Matched {len(matched)} of {len(required)} role-related skills ({score}%). "
                 "The score is a transparent keyword-overlap estimate based on the supplied job description; it is not a hiring decision.") if required else \
                'No job description or recognised role requirements were supplied; fit score is not calculated. Add a job description to calculate role fit.'
    return {
        'document_type': doc_type, 'name': name, 'email': email,
        'phone': phone_match.group(0).strip() if phone_match else None,
        'skills': skills, 'experience_years': max(years) if years else None,
        'education': education, 'job_suitability_score': score,
        'matched_skills': matched, 'required_skills': required,
        'score_status': 'scored' if required else 'job_description_required',
        'strengths': strengths, 'gaps': gaps, 'reasoning': reasoning,
    }


def analyze_document(text, job_description=''):
    data = _extract(text, job_description)
    # Keep factual extraction and fit calculation deterministic and auditable.
    # Do not let an LLM invent candidate facts or overwrite the measured score.
    raw = None
    if data.get('job_suitability_score') is not None:
        data['job_suitability_score'] = max(0, min(100, int(data['job_suitability_score'])))
    for key, value in list(data.items()):
        # Contact fields are intentionally extracted into their dedicated resume attributes.
        # Free-text reasoning and other fields still pass through the PII redactor.
        if key in {'email', 'phone'}: continue
        if isinstance(value, str): data[key] = redact_pii(value)
        elif isinstance(value, list): data[key] = [redact_pii(x) if isinstance(x, str) else x for x in value]
    data['analysis_method'] = 'evidence_based_local'
    data['score_explanation'] = 'Score = matched required skills / total recognised role skills × 100. Only skills found in the resume text count as matches.'
    return data
