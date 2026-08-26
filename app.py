import os
import traceback
from typing import List
from dotenv import load_dotenv
from pydantic import BaseModel
from google import genai
from google.genai import types
from flask import Flask, request, render_template_string

# -------------------------------------------------------------
# 1. LOAD API KEY (ENV + DIRECT FALLBACK)
# -------------------------------------------------------------
load_dotenv()
api_key = os.getenv("GEMINI_API_KEY") or "AQ.Ab8RN6LMOHTCYiQaLS2sdd2vT4EaaVphrv5wcUEdRYWUUVqePA"
client = genai.Client(api_key=api_key)

app = Flask(__name__)

# -------------------------------------------------------------
# 2. DATA SCHEMAS
# -------------------------------------------------------------
class StudentProfile(BaseModel):
    student_id: str
    degree: str
    branch: str
    current_semester: int
    cgpa: float
    skills: List[str]
    location: str

class OpportunityExtracted(BaseModel):
    title: str
    type: str
    organization: str
    deadline: str
    rewards_or_stipend: str

class EvaluationReport(BaseModel):
    is_eligible: bool
    match_score: int
    reasoning: str
    missing_prerequisites: List[str]
    action_plan: List[str]

# -------------------------------------------------------------
# 3. HTML TEMPLATE
# -------------------------------------------------------------
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>CampusOps AI</title>
    <style>
        body { font-family: -apple-system, sans-serif; background: #0d1117; color: #c9d1d9; margin: 0; padding: 20px; }
        .container { max-width: 1200px; margin: 0 auto; }
        .grid { display: flex; gap: 20px; }
        .col { flex: 1; background: #161b22; padding: 20px; border-radius: 8px; border: 1px solid #30363d; }
        input, textarea { width: 100%; padding: 10px; margin-top: 5px; margin-bottom: 15px; background: #0d1117; border: 1px solid #30363d; color: white; border-radius: 5px; box-sizing: border-box; }
        button { background: #238636; color: white; border: none; padding: 12px; border-radius: 5px; cursor: pointer; font-weight: bold; width: 100%; font-size: 16px; }
        button:hover { background: #2ea043; }
        .error-box { background: #4a0f0f; border: 1px solid #ff7b72; color: #ff7b72; padding: 15px; border-radius: 5px; margin-top: 20px; }
        .success-box { background: #161b22; border: 1px solid #238636; padding: 20px; border-radius: 5px; margin-top: 20px; }
    </style>
</head>
<body>
<div class="container">
    <h2 style="text-align: center; color: #58a6ff;">🎓 CampusOps AI Autonomous Pipeline</h2>
    
    <form method="POST">
    <div class="grid">
        <div class="col">
            <h3 style="margin-top: 0;">👤 Student Context</h3>
            <label>Degree</label> <input type="text" name="degree" value="{{ student.degree }}">
            <label>Branch</label> <input type="text" name="branch" value="{{ student.branch }}">
            <label>CGPA</label> <input type="text" name="cgpa" value="{{ student.cgpa }}">
            <label>Skills</label> <textarea name="skills" rows="3">{{ ', '.join(student.skills) }}</textarea>
        </div>

        <div class="col">
            <h3 style="margin-top: 0;">📥 Ingest Opportunity</h3>
            <textarea name="opp_text" rows="8" placeholder="Paste hackathon or job posting here...">{{ raw_text }}</textarea>
            <button type="submit">🚀 Run Agentic Workflow</button>

            {% if error_msg %}
            <div class="error-box">
                <h3 style="margin-top:0;">⚠️ AI Pipeline Failed</h3>
                <p><strong>Error:</strong> {{ error_msg }}</p>
                <hr style="border-color: #ff7b72;">
                <p style="font-size: 12px; font-family: monospace; white-space: pre-wrap;">{{ traceback_info }}</p>
            </div>
            {% endif %}

            {% if report %}
            <div class="success-box">
                <h3 style="color: {% if report.is_eligible %}#3fb950{% else %}#ff7b72{% endif %}; margin-top:0;">
                    {% if report.is_eligible %}✅ QUALIFIED{% else %}❌ NOT QUALIFIED{% endif %} 
                    (Score: {{ report.match_score }}/100)
                </h3>
                <p><strong>Target:</strong> {{ parsed.title }} ({{ parsed.organization }})</p>
                <p><strong>Reasoning:</strong> {{ report.reasoning }}</p>
                
                <h4 style="color: #58a6ff;">Action Plan:</h4>
                <ul style="margin: 0; padding-left: 20px;">
                    {% for step in report.action_plan %}<li>{{ step }}</li>{% endfor %}
                </ul>
            </div>
            {% endif %}
        </div>
    </div>
    </form>
</div>
</body>
</html>
"""

@app.route("/", methods=["GET", "POST"])
def home():
    student_data = StudentProfile(
        student_id="STD_01", degree="B.Tech", branch="Computer Science", current_semester=3,
        cgpa=8.4, skills=["Python", "Data Analysis", "FastAPI"], location="India"
    )
    
    parsed, report, error_msg, traceback_info, raw_text = None, None, None, None, ""

    if request.method == "POST":
        raw_text = request.form.get("opp_text", "").strip()
        
        student_data.degree = request.form.get("degree", student_data.degree)
        student_data.branch = request.form.get("branch", student_data.branch)
        student_data.cgpa = float(request.form.get("cgpa", student_data.cgpa))
        student_data.skills = [s.strip() for s in request.form.get("skills", "").split(",")]

        if raw_text:
            try:
                ext_response = client.models.generate_content(
                    model="gemini-3.6-flash",
                    contents=f"Extract opportunity details:\n\n{raw_text}",
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=OpportunityExtracted,
                        temperature=0.1
                    )
                )
                parsed = OpportunityExtracted.model_validate_json(ext_response.text)

                eval_response = client.models.generate_content(
                    model="gemini-3.6-flash",
                    contents=f"Evaluate student:\n{student_data.model_dump_json()}\n\nAgainst Opp:\n{parsed.model_dump_json()}",
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=EvaluationReport,
                        temperature=0.2
                    )
                )
                report = EvaluationReport.model_validate_json(eval_response.text)

            except Exception as e:
                error_msg = str(e)
                traceback_info = traceback.format_exc()

    return render_template_string(
        HTML_TEMPLATE, 
        student=student_data, 
        parsed=parsed, 
        report=report, 
        error_msg=error_msg, 
        traceback_info=traceback_info, 
        raw_text=raw_text
    )

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=9090, debug=True)