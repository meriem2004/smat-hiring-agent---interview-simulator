import requests
import json
import time
from reportlab.pdfgen import canvas
import io

BASE_URL = "http://localhost:8000"

def create_dummy_pdf(filename, text_content):
    """Creates a simple PDF with text content for testing."""
    c = canvas.Canvas(filename)
    y = 800
    for line in text_content.split('\n'):
        c.drawString(100, y, line)
        y -= 15
    c.save()

def test_step3():
    print("⏳ Waiting for API to start...")
    time.sleep(5)

    # 1. Create a Job
    print("\n1. Creating Job...")
    job_payload = {
        "title": "Machine Learning Engineer",
        "requirements_text": "We need an ML Engineer with Python, TensorFlow, PyTorch, and Kubernetes experience. Masters degree preferred."
    }
    try:
        resp = requests.post(f"{BASE_URL}/jobs", json=job_payload)
        resp.raise_for_status()
        job_id = resp.json()["job_id"]
        print(f"✅ Job created! ID: {job_id}")
        
        # Parse it to get required skills populated
        requests.post(f"{BASE_URL}/jobs/{job_id}/parse")
    except Exception as e:
        print(f"❌ Job creation/parsing failed: {e}")
        return

    # 2. Create a Dummy PDF CV
    cv_text = """
    John Doe
    Experienced Machine Learning Engineer.
    Skills: Python, TensorFlow, SQL, Pandas, Scikit-learn.
    Education: Masters in Computer Science.
    Experience: 5 years building ML models.
    """
    pdf_filename = "dummy_cv.pdf"
    create_dummy_pdf(pdf_filename, cv_text)
    print(f"\n2. Created dummy PDF: {pdf_filename}")

    # 3. Upload Candidate
    print("\n3. Uploading Candidate...")
    try:
        files = {'file': (pdf_filename, open(pdf_filename, 'rb'), 'application/pdf')}
        resp = requests.post(f"{BASE_URL}/candidates", files=files)
        resp.raise_for_status()
        cand_data = resp.json()
        print(f"✅ Candidate uploaded! ID: {cand_data['candidate_id']}")
        print(f"   Extracted: {json.dumps(cand_data['extracted'], indent=2)}")
    except Exception as e:
        print(f"❌ Candidate upload failed: {e}")
        try: print(resp.text) 
        except: pass
        return

    # 4. Search
    print(f"\n4. Hybrid Search for Job {job_id}...")
    # Wait a sec for indexing
    time.sleep(2)
    try:
        resp = requests.post(f"{BASE_URL}/jobs/{job_id}/search?top_n=5")
        resp.raise_for_status()
        results = resp.json()
        print(f"✅ Search returned {len(results)} candidates:")
        for r in results:
            print(f" - {r['name']} (Score: {r['score']}) | Skills: {r['skills']}")
    except Exception as e:
         print(f"❌ Search failed: {e}")
         try: print(resp.text)
         except: pass

if __name__ == "__main__":
    test_step3()
