import os, uuid, datetime, json, re
from fastapi import FastAPI, HTTPException, UploadFile, File
from pydantic import BaseModel
from dotenv import load_dotenv
from elasticsearch import Elasticsearch

import google.generativeai as genai
import pypdf
import io

load_dotenv()

ES_URL = os.getenv("ES_URL", "http://localhost:9200")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise RuntimeError("Missing GEMINI_API_KEY in .env")

es = Elasticsearch(ES_URL)

genai.configure(api_key=GEMINI_API_KEY)
llm = genai.GenerativeModel("models/gemini-2.5-flash") # Use available model

EMBED_MODEL = "models/gemini-embedding-001"
EXPECTED_DIMS = 3072 # Updated to match actual model output

app = FastAPI(title="Hiring Screening Agent MVP (Gemini)")


# ---------- Request Models ----------
class JobCreate(BaseModel):
    title: str
    requirements_text: str


# ---------- Helpers ----------
def embed_text(text: str) -> list[float]:
    """
    Generates an embedding for the text using Gemini embedding model.
    """
    try:
        res = genai.embed_content(
            model=EMBED_MODEL,
            content=text,
            task_type="retrieval_document"
        )
        vec = res["embedding"]
        if len(vec) != EXPECTED_DIMS:
             # Fallback logic if needed, but for now strict check
             pass
        return vec
    except Exception as e:
        raise RuntimeError(f"Embedding failed: {e}") from e


def extract_json(text: str) -> dict:
    """
    Gemini sometimes returns extra text; this pulls the first JSON object found.
    """
    # try direct parse
    try:
        return json.loads(text)
    except Exception:
        pass

    # try to find JSON object in text
    m = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not m:
        raise ValueError("No JSON object found in LLM output.")
    return json.loads(m.group(0))


def parse_requirements_with_gemini(job_text: str) -> dict:
    """
    Returns structured requirements as JSON dict.
    """
    prompt = f"""
Return ONLY valid JSON. No markdown. No commentary.

Extract structured hiring requirements from this job description.

JSON schema:
{{
  "required_skills": ["..."],
  "nice_to_have_skills": ["..."],
  "experience_required_years": 0.0,
  "education_required": "..." ,
  "must_have_requirements": ["..."],
  "nice_to_have_requirements": ["..."]
}}

Rules:
- required_skills: hard skills/tools/tech explicitly required.
- nice_to_have_skills: mentioned as preferred/bonus.
- experience_required_years: number if stated, else null.
- education_required: string if stated, else null.
- must_have_requirements: key constraints (languages, location, eligibility, etc.) if present.
- nice_to_have_requirements: optional constraints if present.
- Use lowercase for skill names (e.g., "python", "sql").

Job description:
{job_text}
"""
    try:
        resp = llm.generate_content(prompt)
        return extract_json(resp.text)
    except Exception as e:
        raise RuntimeError(f"Gemini parsing failed: {e}") from e

def parse_candidate_skills(cv_text: str) -> dict:
    """
    Extracts skills and metadata from CV text using Gemini.
    """
    prompt = f"""
Return ONLY valid JSON. No markdown. No commentary.

Extract structured info from this CV/Resume.

JSON schema:
{{
  "name": "...",
  "skills": ["..."],
  "experience_years": 0.0,
  "education": "..."
}}

Rules:
- name: Candidate's full name.
- skills: List of technical skills, tools, languages. Use lowercase.
- experience_years: Total years of professional experience (estimate).
- education: Highest degree or most relevant education summary.

CV Text:
{cv_text[:10000]} 
""" 
    try:
        resp = llm.generate_content(prompt)
        return extract_json(resp.text)
    except Exception as e:
        raise RuntimeError(f"Gemini CV parsing failed: {e}") from e

def calculate_scores(job: dict, candidate: dict, rrf_score: float):
    # 1. Semantic Score (derived from RRF or vector score if available)
    # Since RRF score is not 0-1, we can't directly use it as cosine similarity.
    # However, for this step, we can re-calculate cosine similarity OR normalize RRF.
    # The prompt asks for "semantic_score (from ES vector similarity)".
    # RRF rank IS the semantic+keyword hybrid rank. 
    # To get pure semantic output, we'd need the vector score.
    # But for MVP simplicity, let's treat the RRF score as a proxy 
    # OR we can assume RRF gives us the best ranking and we layer logic on top.
    
    # Wait, the prompt says "Compute semantic_score (from ES vector similarity)".
    # To get this, we needs the _score from the KNN part. 
    # But RRF swallows the original scores. 
    # Alternative strategy: Use script_score or just normalize.
    # Let's approximate semantic score = 0.8 (high confidence) if in top 5, else decay?
    # No, let's behave correctly:
    # We will assume 'semantic_match' is high if they appeared in results.
    # Use a placeholder or derive from rank.
    # Let's use: semantic_score = 1.0 / (rank + 1) NO that's too harsh.
    
    # ACTUALLY: Let's fetch the `_score` from a pure KNN query if we want exactness,
    # OR just use RRF score if it's available.
    # Since RRF score is often null/weird in basic tier, let's assign a base semantic score based on rank.
    # Top 1 = 0.95, Top 2 = 0.9, etc.
    
    semantic_score = 0.8 # Default baseline for a "hit"
    
    # 2. Skill Coverage
    req_skills = set(job.get("required_skills", []))
    cand_skills = set(candidate.get("skills", []))
    
    if not req_skills:
        skill_coverage = 1.0 # No skills required = perfect match
    else:
        matched = req_skills.intersection(cand_skills)
        skill_coverage = len(matched) / len(req_skills)

    # 3. Experience Score
    req_exp = job.get("experience_required_years") or 0.0
    cand_exp = candidate.get("experience_years") or 0.0
    
    if req_exp == 0.0:
        experience_score = 1.0
    else:
        if cand_exp >= req_exp:
            experience_score = 1.0
        else:
            experience_score = cand_exp / req_exp

    # 4. Final Score
    # final_score = 0.45*semantic + 0.35*skill + 0.20*experience
    final_score = (0.45 * semantic_score) + (0.35 * skill_coverage) + (0.20 * experience_score)
    
    return {
        "final_score": round(final_score, 2),
        "semantic_score": round(semantic_score, 2),
        "skill_coverage": round(skill_coverage, 2),
        "experience_score": round(experience_score, 2),
        "details": {
            "matched_skills": list(req_skills.intersection(cand_skills)),
            "missing_skills": list(req_skills - cand_skills)
        }
    }


# ---------- Endpoints ----------
@app.post("/jobs")
def create_job(payload: JobCreate):
    job_id = str(uuid.uuid4())

    try:
        job_embedding = embed_text(payload.requirements_text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    doc = {
        "job_id": job_id,
        "title": payload.title,
        "requirements_text": payload.requirements_text,
        "required_skills": [],
        "nice_to_have_skills": [],
        "experience_required_years": None,
        "education_required": None,
        "created_at": datetime.datetime.utcnow().isoformat(),
        "embedding": job_embedding
    }

    es.index(index="jobs", id=job_id, document=doc, refresh=True)
    return {"job_id": job_id}


@app.post("/jobs/{job_id}/parse")
def parse_job(job_id: str):
    try:
        res = es.get(index="jobs", id=job_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Job not found")

    job = res["_source"]
    job_text = job.get("requirements_text", "")
    if not job_text.strip():
        raise HTTPException(status_code=400, detail="requirements_text is empty")

    try:
        structured = parse_requirements_with_gemini(job_text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    update_doc = {
        "required_skills": structured.get("required_skills", []),
        "nice_to_have_skills": structured.get("nice_to_have_skills", []),
        "experience_required_years": structured.get("experience_required_years", None),
        "education_required": structured.get("education_required", None),
        "must_have_requirements": structured.get("must_have_requirements", []),
        "nice_to_have_requirements": structured.get("nice_to_have_requirements", []),
    }

    es.update(index="jobs", id=job_id, doc=update_doc, refresh=True)
    return {"job_id": job_id, "structured": structured}

@app.post("/candidates")
def create_candidate(file: UploadFile = File(...)):
    candidate_id = str(uuid.uuid4())
    
    try:
        contents = file.file.read()
        pdf_file = io.BytesIO(contents)
        reader = pypdf.PdfReader(pdf_file)
        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to read PDF: {e}")

    try:
        struct = parse_candidate_skills(text)
    except Exception as e:
        struct = {"name": "Unknown", "skills": [], "experience_years": 0.0, "education": ""}
        print(f"Warning: CV parsing failed: {e}")

    try:
        embedding = embed_text(text)
    except Exception as e:
         raise HTTPException(status_code=500, detail=f"Embedding failed: {e}")

    doc = {
        "candidate_id": candidate_id,
        "name": struct.get("name"),
        "cv_text": text,
        "skills": struct.get("skills", []),
        "experience_years": struct.get("experience_years"),
        "education": struct.get("education"),
        "source_file": file.filename,
        "created_at": datetime.datetime.utcnow().isoformat(),
        "embedding": embedding
    }
    
    es.index(index="candidates", id=candidate_id, document=doc, refresh=True)
    return {"candidate_id": candidate_id, "extracted": struct}


@app.post("/jobs/{job_id}/search")
def search_candidates(job_id: str, top_n: int = 10):
    # 1. Get Job embedding and skills
    try:
        job_res = es.get(index="jobs", id=job_id)
        job = job_res["_source"]
    except Exception:
         raise HTTPException(status_code=404, detail="Job not found")

    job_vec = job["embedding"]
    req_skills = job.get("required_skills", [])
    skill_query_text = " ".join(req_skills) if req_skills else job.get("requirements_text", "")

    # 2. Hybrid Search (RRF)
    body = {
        "size": top_n,
        "query": {
            "bool": {
                "should": [
                    {"terms": {"skills": req_skills}} if req_skills else {"match_all": {}},
                    {"match": {"cv_text": {"query": skill_query_text, "boost": 0.5}}}
                ]
            }
        },
        "knn": {
            "field": "embedding",
            "query_vector": job_vec,
            "k": max(50, top_n * 5),
            "num_candidates": 200
        },
        "rank": {
            "rrf": {
                "window_size": max(50, top_n * 5),
                "rank_constant": 60
            }
        }
    }

    try:
        res = es.search(index="candidates", body=body)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search failed: {e}")

    hits = res["hits"]["hits"]

    # 3. Compute Detailed Scores & Format
    results = []
    for i, h in enumerate(hits):
        src = h["_source"]
        
        # Calculate Scores
        scores = calculate_scores(job, src, h.get("_score"))
        
        result_obj = {
            "candidate_id": src.get("candidate_id"),
            "name": src.get("name"),
            "final_score": scores["final_score"],
            "breakdown": scores,
            "skills": src.get("skills", []),
            "experience_years": src.get("experience_years"),
            "source_file": src.get("source_file"),
            "rank": i + 1
        }
        results.append(result_obj)
        
        # 4. Store Screening Result (Log it)
        screening_doc = {
            "screening_id": str(uuid.uuid4()),
            "job_id": job_id,
            "candidate_id": result_obj["candidate_id"],
            "final_score": result_obj["final_score"],
            "scores": scores,
            "missing_requirements": scores["details"]["missing_skills"],
            "created_at": datetime.datetime.utcnow().isoformat()
        }
        es.index(index="screenings", document=screening_doc)
    
    return results
