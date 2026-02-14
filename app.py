import streamlit as st
import requests
import pandas as pd
import json
from elasticsearch import Elasticsearch
import os
from dotenv import load_dotenv

# Load Env
load_dotenv()
ES_URL = os.getenv("ES_URL", "http://localhost:9200")
API_URL = "http://localhost:8000"

st.set_page_config(page_title="AI Hiring Agent", layout="wide")

st.title("🤖 Smart Internship & Hiring Agent")

# Tabs
tab1, tab2, tab3 = st.tabs(["1. Create Job", "2. Upload Candidates", "3. Screening Dashboard"])

# ----------------- TAB 1: CREATE JOB -----------------
with tab1:
    st.header("Create a New Job Position")
    
    job_title = st.text_input("Job Title", placeholder="e.g. Machine Learning Intern")
    job_desc = st.text_area("Job Description / Requirements", height=200, placeholder="Paste the full job description here...")
    
    if st.button("Create Job"):
        if not job_title or not job_desc:
            st.error("Please fill in both fields.")
        else:
            with st.spinner("Creating Job & Extracting Requirements..."):
                try:
                    # 1. Create
                    payload = {"title": job_title, "requirements_text": job_desc}
                    res = requests.post(f"{API_URL}/jobs", json=payload)
                    res.raise_for_status()
                    job_id = res.json()["job_id"]
                    
                    # 2. Parse
                    res_parse = requests.post(f"{API_URL}/jobs/{job_id}/parse")
                    res_parse.raise_for_status()
                    
                    st.success(f"Job Created Successfully! ID: {job_id}")
                    st.json(res_parse.json().get("structured"))
                    
                except Exception as e:
                    st.error(f"Error creating job: {e}")

# ----------------- TAB 2: UPLOAD CANDIDATES -----------------
with tab2:
    st.header("Upload Candidate CVs")
    
    uploaded_files = st.file_uploader("Upload PDF Resumes", type=["pdf"], accept_multiple_files=True)
    
    if st.button("Process & Index CVs") and uploaded_files:
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        success_count = 0
        total_files = len(uploaded_files)
        
        for i, file in enumerate(uploaded_files):
            status_text.text(f"Processing {file.name}...")
            try:
                files = {"file": (file.name, file, "application/pdf")}
                res = requests.post(f"{API_URL}/candidates", files=files)
                if res.status_code == 200:
                    success_count += 1
            except Exception as e:
                st.error(f"Failed to upload {file.name}: {e}")
            
            progress_bar.progress((i + 1) / total_files)
            
        st.success(f"Processed {success_count}/{total_files} candidates.")

# ----------------- TAB 3: DASHBOARD -----------------
with tab3:
    st.header("Screening Dashboard")
    
    # helper to fetch jobs
    try:
        es = Elasticsearch(ES_URL)
        # Fetch last 20 jobs
        jobs_res = es.search(index="jobs", body={"size": 20, "sort": [{"created_at": "desc"}]})
        jobs_list = jobs_res["hits"]["hits"]
        
        job_options = {j["_source"]["title"] + f" ({j['_id']})": j["_id"] for j in jobs_list}
        
        selected_job_label = st.selectbox("Select Role to Screen", options=list(job_options.keys()))
        
        if st.button("Run Screening") and selected_job_label:
            selected_job_id = job_options[selected_job_label]
            
            with st.spinner("Running Hybrid Search & AI Scoring..."):
                try:
                    res = requests.post(f"{API_URL}/jobs/{selected_job_id}/search?top_n=20")
                    res.raise_for_status()
                    results = res.json()
                    
                    if not results:
                        st.warning("No matching candidates found.")
                    else:
                        # Prepare DataFrame
                        df_data = []
                        for r in results:
                            df_data.append({
                                "Rank": r["rank"],
                                "Name": r["name"],
                                "Final Score": r["final_score"],
                                "Semantic Score": r["breakdown"]["semantic_score"],
                                "Skills Match": r["breakdown"]["skill_coverage"],
                                "Exp Score": r["breakdown"]["experience_score"],
                                "Experience (Yrs)": r["experience_years"],
                                "Matched Skills": ", ".join(r["breakdown"]["details"]["matched_skills"]),
                                "Missing Skills": ", ".join(r["breakdown"]["details"]["missing_skills"]),
                                "Source File": r["source_file"]
                            })
                        
                        df = pd.DataFrame(df_data)
                        
                        # Display Metrics
                        top_candidate = df.iloc[0]
                        c1, c2, c3 = st.columns(3)
                        c1.metric("Top Candidate", top_candidate["Name"])
                        c2.metric("Top Score", top_candidate["Final Score"])
                        c3.metric("Candidates Screened", len(df))
                        
                        # Main Table
                        st.dataframe(df.style.background_gradient(subset=["Final Score"], cmap="Greens"))
                        
                        # Download Buttons
                        csv = df.to_csv(index=False).encode('utf-8')
                        st.download_button("Download CSV", csv, "screening_results.csv", "text/csv")
                        
                        st.download_button("Download JSON", json.dumps(results, indent=2), "screening_results.json", "application/json")
                        
                        # Candidate Details Expander
                        st.subheader("Candidate Details")
                        for r in results:
                            with st.expander(f"#{r['rank']} {r['name']} (Score: {r['final_score']})"):
                                c1, c2 = st.columns(2)
                                with c1:
                                    st.write(f"**Experience:** {r['experience_years']} years")
                                    st.write(f"**Education:** {r.get('education', 'N/A')}")
                                    st.write(f"**Source:** {r['source_file']}")
                                with c2:
                                    st.write("**Matched Skills:**")
                                    st.success(", ".join(r["breakdown"]["details"]["matched_skills"]))
                                    st.write("**Missing Skills:**")
                                    st.error(", ".join(r["breakdown"]["details"]["missing_skills"]))
                                    
                except Exception as e:
                    st.error(f"Screening failed: {e}")
                    
    except Exception as e:
        st.error(f"Could not connect to Elasticsearch: {e}")
