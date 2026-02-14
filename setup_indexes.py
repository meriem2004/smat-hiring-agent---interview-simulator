import os
from elasticsearch import Elasticsearch
from dotenv import load_dotenv

load_dotenv()
es_url = os.getenv("ES_URL", "http://localhost:9200")
es = Elasticsearch(es_url)

# Index 1: jobs
jobs_mapping = {
  "mappings": {
    "properties": {
      "job_id": { "type": "keyword" },
      "title": { "type": "text" },
      "requirements_text": { "type": "text" },
      "required_skills": { "type": "keyword" },
      "nice_to_have_skills": { "type": "keyword" },
      "created_at": { "type": "date" },
      "embedding": {
        "type": "dense_vector",
        "dims": 1536,
        "index": True,
        "similarity": "cosine"
      }
    }
  }
}

# Index 2: candidates
candidates_mapping = {
  "mappings": {
    "properties": {
      "candidate_id": { "type": "keyword" },
      "name": { "type": "text" },
      "cv_text": { "type": "text" },
      "skills": { "type": "keyword" },
      "experience_years": { "type": "float" },
      "education": { "type": "text" },
      "source_file": { "type": "keyword" },
      "created_at": { "type": "date" },
      "embedding": {
        "type": "dense_vector",
        "dims": 1536,
        "index": True,
        "similarity": "cosine"
      }
    }
  }
}

# Index 3: screenings
screenings_mapping = {
  "mappings": {
    "properties": {
      "screening_id": { "type": "keyword" },
      "job_id": { "type": "keyword" },
      "candidate_id": { "type": "keyword" },
      "final_score": { "type": "float" },
      "scores": { "type": "object" },
      "missing_requirements": { "type": "keyword" },
      "risks": { "type": "text" },
      "interview_questions": { "type": "text" },
      "explanation": { "type": "text" },
      "created_at": { "type": "date" }
    }
  }
}

def create_index(name, body):
    if es.indices.exists(index=name):
        print(f"Index '{name}' already exists.")
    else:
        es.indices.create(index=name, body=body)
        print(f"✅ Index '{name}' created.")

try:
    if es.ping():
        print("Connected to Elasticsearch")
        create_index("jobs", jobs_mapping)
        create_index("candidates", candidates_mapping)
        create_index("screenings", screenings_mapping)
    else:
        print("Could not connect to Elasticsearch")
except Exception as e:
    print(f"Error: {e}")
