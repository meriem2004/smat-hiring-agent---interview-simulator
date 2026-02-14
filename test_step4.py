import requests
import json
import time

BASE_URL = "http://localhost:8000"

def test_scoring():
    print("⏳ Waiting for API to start...")
    time.sleep(5)
    
    # 1. Create Job
    print("\n1. Creating Job...")
    job_payload = {
        "title": "Machine Learning Engineer",
        "requirements_text": "Required: Python, TensorFlow. Experience: 3 years."
    }
    resp = requests.post(f"{BASE_URL}/jobs", json=job_payload)
    job_id = resp.json()["job_id"]
    requests.post(f"{BASE_URL}/jobs/{job_id}/parse")
    print(f"✅ Job ID: {job_id}")

    # 2. Search (expecting scores)
    print(f"\n2. Searching Candidates for Job {job_id}...")
    try:
        resp = requests.post(f"{BASE_URL}/jobs/{job_id}/search?top_n=5")
        resp.raise_for_status()
        results = resp.json()
        
        print(f"✅ Found {len(results)} candidates.")
        for r in results:
            print(f"\nCandidate: {r['name']}")
            print(f"  Final Score: {r['final_score']}")
            print(f"  Breakdown: {json.dumps(r['breakdown'], indent=2)}")
            
    except Exception as e:
        print(f"❌ Search failed: {e}")
        try: print(resp.text)
        except: pass

if __name__ == "__main__":
    test_scoring()
