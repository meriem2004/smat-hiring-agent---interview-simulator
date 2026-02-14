import requests
import json
import time

BASE_URL = "http://localhost:8000"

def test_api():
    print("⏳ Waiting for API to start...")
    time.sleep(5) # Give uvicorn a moment

    print(f"\n1. Testing POST {BASE_URL}/jobs ...")
    job_payload = {
        "title": "Data Analyst Intern",
        "requirements_text": "We are looking for a data analyst intern. Requirements: Python, SQL, dashboards (Power BI/Tableau), basic statistics. Bonus: Elasticsearch, Streamlit. 3+ months internship."
    }
    
    try:
        resp = requests.post(f"{BASE_URL}/jobs", json=job_payload)
        resp.raise_for_status()
        data = resp.json()
        job_id = data["job_id"]
        print(f"✅ Job created! ID: {job_id}")
    except Exception as e:
        print(f"❌ Create Job failed: {e}")
        try: print(resp.text)
        except: pass
        return

    print(f"\n2. Testing POST {BASE_URL}/jobs/{job_id}/parse ...")
    try:
        resp = requests.post(f"{BASE_URL}/jobs/{job_id}/parse")
        resp.raise_for_status()
        data = resp.json()
        print("✅ Job parsed successfully!")
        print("Structured Data:")
        print(json.dumps(data["structured"], indent=2))
    except Exception as e:
        print(f"❌ Parse Job failed: {e}")
        try: print(resp.text)
        except: pass

if __name__ == "__main__":
    test_api()
