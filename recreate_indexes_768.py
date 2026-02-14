import os
from elasticsearch import Elasticsearch
from dotenv import load_dotenv

load_dotenv()
es_url = os.getenv("ES_URL", "http://localhost:9200")
es = Elasticsearch(es_url)

# Define 768-dim mappings
jobs_mapping = {
  "mappings": {
    "properties": {
      "job_id": { "type": "keyword" },
      "title": { "type": "text" },
      "requirements_text": { "type": "text" },
      "required_skills": { "type": "keyword" },
      "nice_to_have_skills": { "type": "keyword" },
      "experience_required_years": { "type": "float" }, # Added field
      "education_required": { "type": "text" },        # Added field
      "created_at": { "type": "date" },
      "embedding": {
        "type": "dense_vector",
        "dims": 768,       # CHANGED to 768
        "index": True,
        "similarity": "cosine"
      }
    }
  }
}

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
        "dims": 768,       # CHANGED to 768
        "index": True,
        "similarity": "cosine"
      }
    }
  }
}

indexes = {"jobs": jobs_mapping, "candidates": candidates_mapping}

for index_name, mapping in indexes.items():
    if es.indices.exists(index=index_name):
        es.indices.delete(index=index_name)
        print(f"Deleted old index '{index_name}'")
    
    es.indices.create(index=index_name, body=mapping)
    print(f"✅ Created index '{index_name}' with dims=768")
