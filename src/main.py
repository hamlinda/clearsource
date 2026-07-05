import os
import uuid
import logging
from flask import Flask, request, jsonify, send_from_directory, make_response
from dotenv import load_dotenv
from src.agents.orchestrator import PlagiarismOrchestrator

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

# Load config
load_dotenv()

API_HOST = os.getenv("API_HOST", "127.0.0.1")
API_PORT = int(os.getenv("API_PORT", "8000"))
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL_INGEST = os.getenv("OLLAMA_MODEL_INGEST", "gemma3:latest")
OLLAMA_MODEL_COMPARE = os.getenv("OLLAMA_MODEL_COMPARE", "gemma3:latest")
OLLAMA_MODEL_EMBED = os.getenv("OLLAMA_MODEL_EMBED", "nomic-embed-text:latest")
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "uploads")
REPORT_DIR = os.getenv("REPORT_DIR", "reports")

# Initialize paths
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(REPORT_DIR, exist_ok=True)

app = Flask(__name__, static_folder="static", static_url_path="")

# Initialize multi-agent orchestrator
orchestrator = PlagiarismOrchestrator(
    ollama_url=OLLAMA_BASE_URL,
    ingest_model=OLLAMA_MODEL_INGEST,
    compare_model=OLLAMA_MODEL_COMPARE,
    embed_model=OLLAMA_MODEL_EMBED,
    upload_dir=UPLOAD_DIR,
    report_dir=REPORT_DIR
)

# Start orchestrator worker
orchestrator.start()

# Allowed extensions
ALLOWED_EXTENSIONS = {'.txt', '.md', '.py', '.json', '.csv', '.pdf', '.docx'}
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10MB

def get_file_extension(filename: str) -> str:
    _, ext = os.path.splitext(filename.lower())
    return ext

@app.route("/")
def serve_dashboard():
    """Serves the dashboard main HTML."""
    return send_from_directory("static", "index.html")

@app.route("/api/upload", methods=["POST"])
def upload_files():
    """Endpoint to receive multiple file uploads."""
    if "files" not in request.files:
        return jsonify({"error": "No file part in request."}), 400

    files = request.files.getlist("files")
    if not files or files[0].filename == '':
        return jsonify({"error": "No files selected."}), 400

    job_ids = []
    
    for file in files:
        filename = file.filename
        ext = get_file_extension(filename)
        
        # Security validation: check extension
        if ext not in ALLOWED_EXTENSIONS:
            return jsonify({"error": f"Extension not allowed: {ext}"}), 400
            
        # Security validation: check size (read into memory to verify size limit)
        file.seek(0, os.SEEK_END)
        size = file.tell()
        file.seek(0)
        
        if size > MAX_FILE_SIZE_BYTES:
            return jsonify({"error": f"File '{filename}' exceeds size limit of 10MB."}), 400
            
        # Secure filename generation: use UUID for local storage
        stored_filename = f"{uuid.uuid4()}{ext}"
        filepath = os.path.join(UPLOAD_DIR, stored_filename)
        
        # Save file securely
        file.save(filepath)
        
        # Queue the job
        job_id = orchestrator.add_job(filepath, filename)
        job_ids.append({
            "filename": filename,
            "job_id": job_id
        })

    return jsonify({
        "message": f"Successfully queued {len(job_ids)} file(s) for analysis.",
        "jobs": job_ids
    }), 201

@app.route("/api/jobs", methods=["GET"])
def list_jobs():
    """Returns lists of all current and historical jobs."""
    return jsonify(orchestrator.list_jobs())

@app.route("/api/jobs/<job_id>", methods=["GET"])
def get_job(job_id):
    """Returns status, progress and live trace logs for a specific job."""
    # Ensure job_id doesn't contain path separators
    sanitized_id = os.path.basename(job_id)
    status = orchestrator.get_job_status(sanitized_id)
    if not status:
        return jsonify({"error": "Job not found."}), 404
    return jsonify(status)

@app.route("/api/reports/<job_id>", methods=["GET"])
def get_report_data(job_id):
    """Retrieves aggregated JSON report data."""
    sanitized_id = os.path.basename(job_id)
    report_file = f"report_{sanitized_id}.json"
    path = os.path.join(REPORT_DIR, report_file)
    
    if not os.path.exists(path):
        return jsonify({"error": "Report not found."}), 404
        
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return jsonify(data)
    except Exception as e:
        return jsonify({"error": f"Could not read report: {e}"}), 500

@app.route("/api/reports/<job_id>/download/<fmt>", methods=["GET"])
def download_report(job_id, fmt):
    """Downloads report files in specified format (json, md, csv)."""
    sanitized_id = os.path.basename(job_id)
    if fmt not in ["json", "md", "csv"]:
        return jsonify({"error": "Invalid format."}), 400
        
    report_file = f"report_{sanitized_id}.{fmt}"
    path = os.path.join(REPORT_DIR, report_file)
    
    if not os.path.exists(path):
        return jsonify({"error": "Report file not found."}), 404
        
    # Serve file download securely with correct headers
    response = make_response(send_from_directory(REPORT_DIR, report_file, as_attachment=True))
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response

# Handle JSON imports in python
import json

if __name__ == "__main__":
    logger.info(f"Starting server on {API_HOST}:{API_PORT}")
    # Bound to API_HOST and API_PORT (listening locally by default)
    app.run(host=API_HOST, port=API_PORT, debug=False)
