import os, uuid, datetime
from elasticsearch import Elasticsearch
from dotenv import load_dotenv

load_dotenv()
es = Elasticsearch(os.getenv("ES_URL"))

job_id = str(uuid.uuid4())
doc = {
    "job_id": job_id,
    "title": "Data Analyst Intern",
    "requirements_text": "Python, SQL, dashboards, basic stats.",
    "required_skills": ["python", "sql", "statistics"],
    "nice_to_have_skills": ["elasticsearch", "streamlit"],
    "created_at": datetime.datetime.utcnow().isoformat(),
    "embedding": [0.0] * 1536  # placeholder for now
}

es.index(index="jobs", id=job_id, document=doc, refresh=True)
res = es.get(index="jobs", id=job_id)

print("✅ Indexed job_id:", res["_source"]["job_id"])
print("Title:", res["_source"]["title"])
