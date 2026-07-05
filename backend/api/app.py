"""
MODULE NAME: app.py

LAYMEN'S EVALUATION:
This file is the main entry point for the Backend API. It starts the web server that provides all the API connections (endpoints) that the independent frontend uses to upload files, check progress, and download reports. It also acts as the central manager that launches the background processing engine.

TECHNICAL EVALUATION:
This file implements a Flask web application serving a headless REST API with CORS enabled. It initializes the `PlagiarismOrchestrator` which runs in a background daemon thread. The API routes handle secure file uploads (with extension and size validation), job status polling, and report retrieval. It relies on environment variables for configuration.

INTERNAL CONNECTIONS:
- Inputs from: Cross-origin HTTP requests from the decoupled frontend.
- Outputs to: `backend.engine.agents.orchestrator.PlagiarismOrchestrator` (for queuing jobs and retrieving status/reports).
"""
import os
import uuid
import logging
from flask import Flask, request, jsonify, send_from_directory, make_response
from flask_cors import CORS
from dotenv import load_dotenv
from backend.engine.agents.orchestrator import PlagiarismOrchestrator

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

app = Flask(__name__)
CORS(app) # Enable Cross-Origin Resource Sharing for the independent frontend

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
    """
    Extracts and lowercases the file extension from a given filename.

    Args:
        filename (str): The full name of the file (e.g., "document.txt").

    Returns:
        str: The lowercase file extension, including the dot (e.g., ".txt").
    """
    _, ext = os.path.splitext(filename.lower())
    return ext



@app.route("/api/upload", methods=["POST"])
def upload_files():
    """
    Endpoint to receive multiple file uploads and queue them for analysis.

    Validates file extensions against `ALLOWED_EXTENSIONS` and enforces a maximum
    file size limit (`MAX_FILE_SIZE_BYTES`). Securely saves files using UUIDs to prevent
    directory traversal or filename collisions, then queues them in the orchestrator.

    Returns:
        Tuple[Response, int]: A JSON response containing a success message and list of queued jobs, 
                              or an error message, along with the corresponding HTTP status code.
    """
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
    """
    Returns a list of all current and historical jobs.

    Returns:
        Response: A JSON array of job summaries containing job ID, filename, status, and progress.
    """
    return jsonify(orchestrator.list_jobs())

@app.route("/api/jobs/<job_id>", methods=["GET"])
def get_job(job_id: str):
    """
    Returns real-time status, progress, and trace logs for a specific job.

    Args:
        job_id (str): The unique UUID of the job.

    Returns:
        Tuple[Response, int]: A JSON response containing job details, or a 404 error if not found.
    """
    # Ensure job_id doesn't contain path separators
    sanitized_id = os.path.basename(job_id)
    status = orchestrator.get_job_status(sanitized_id)
    if not status:
        return jsonify({"error": "Job not found."}), 404
    return jsonify(status)

@app.route("/api/reports/<job_id>", methods=["GET"])
def get_report_data(job_id: str):
    """
    Retrieves the aggregated JSON report data for a completed job.

    Args:
        job_id (str): The unique UUID of the job.

    Returns:
        Tuple[Response, int]: A JSON payload of the full plagiarism report, or a 404/500 error on failure.
    """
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
def download_report(job_id: str, fmt: str):
    """
    Downloads the final report in the specified format.

    Args:
        job_id (str): The unique UUID of the job.
        fmt (str): The requested file format ("json", "md", or "csv").

    Returns:
        Tuple[Response, int]: A downloadable file attachment response, or an HTTP error payload.
    """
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
