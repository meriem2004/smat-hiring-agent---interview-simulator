import requests
import json
import time

BASE_URL = "http://localhost:8000"

def debug_rrf():
    # Assume job and candidate already exist from previous run
    # Just list jobs to pick one
    # For MVP, just create a new one to be sure
    
    print("\nCreating Job...")
    job_payload = {
        "title": "Machine Learning Engineer",
        "requirements_text": "Python TensorFlow"
    }
    resp = requests.post(f"{BASE_URL}/jobs", json=job_payload)
    job_id = resp.json()["job_id"]
    requests.post(f"{BASE_URL}/jobs/{job_id}/parse") # ensure skills
    
    print(f"Job ID: {job_id}")
    time.sleep(1)

    print("Searching...")
    resp = requests.post(f"{BASE_URL}/jobs/{job_id}/search?top_n=5")
    print(f"Status: {resp.status_code}")
    if resp.status_code == 200:
        print(json.dumps(resp.json(), indent=2))
    else:
        print(resp.text)

if __name__ == "__main__":
    debug_rrf()
