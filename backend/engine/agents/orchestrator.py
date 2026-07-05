"""
MODULE NAME: orchestrator.py

LAYMEN'S EVALUATION:
This file is the "Manager" or "Conductor" of the system. It receives files uploaded by the user, puts them in a queue, and then tells all the other agents (the reader, the researcher, the detective, and the accountant) exactly when and how to do their jobs in the correct order. It runs continuously in the background so the website doesn't freeze while long documents are being analyzed.

TECHNICAL EVALUATION:
Implements `PlagiarismOrchestrator`, a threaded background task manager that coordinates the sequential execution of the multi-agent pipeline (`DocumentIngestionAgent` -> `SearchRetrievalAgent` -> `ComparativeAnalysisAgent` -> `ReportAggregationAgent`). It manages a thread-safe state dictionary (`self.jobs`) secured by a `threading.Lock`, allowing asynchronous REST API endpoints to safely poll job progress and real-time execution logs.

INTERNAL CONNECTIONS:
- Inputs from: `backend.api.app.py` (API endpoints queuing jobs and requesting state).
- Outputs to: All component agents (`ingestion`, `search`, `comparative`, `aggregation`).
"""
import os
import uuid
import queue
import threading
import logging
from typing import Dict, List, Optional
from backend.engine.utils.extractors import extract_text_from_file
from backend.engine.agents.ingestion import DocumentIngestionAgent
from backend.engine.agents.search import SearchRetrievalAgent
from backend.engine.agents.comparative import ComparativeAnalysisAgent
from backend.engine.agents.aggregation import ReportAggregationAgent

logger = logging.getLogger(__name__)

class PlagiarismOrchestrator:
    """
    A thread-safe manager that orchestrates the execution of the multi-agent pipeline,
    maintains job state, and manages the background processing queue.
    """
    def __init__(self, ollama_url: str, ingest_model: str, compare_model: str, embed_model: str, upload_dir: str, report_dir: str):
        """
        Initializes the orchestrator and instantiates all required sub-agents.

        Args:
            ollama_url (str): The local URL endpoint for the Ollama inference server.
            ingest_model (str): The LLM used for extracting search queries.
            compare_model (str): The LLM used for plagiarism and AI probability analysis.
            embed_model (str): The embedding model used for vector similarity pre-filtering.
            upload_dir (str): Directory where incoming document uploads are staged.
            report_dir (str): Directory where finalized JSON/MD/CSV reports are written.
        """
        self.ollama_url = ollama_url
        self.ingest_model = ingest_model
        self.compare_model = compare_model
        self.embed_model = embed_model
        self.upload_dir = upload_dir
        self.report_dir = report_dir

        self.jobs: Dict[str, Dict] = {}
        self.queue = queue.Queue()
        self.lock = threading.Lock()
        
        # Initialize agents
        self.ingestion_agent = DocumentIngestionAgent(ollama_url, ingest_model)
        self.search_agent = SearchRetrievalAgent(max_results_per_query=3)
        self.comparative_agent = ComparativeAnalysisAgent(ollama_url, compare_model, embed_model)
        self.aggregation_agent = ReportAggregationAgent(report_dir)

        # Worker thread management
        self.worker_thread: Optional[threading.Thread] = None
        self.stop_worker = False

    def start(self):
        """
        Starts the background worker thread if it is not already running.
        
        This method is idempotent and thread-safe.
        """
        with self.lock:
            if self.worker_thread is None or not self.worker_thread.is_alive():
                self.stop_worker = False
                self.worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
                self.worker_thread.start()
                logger.info("Background orchestrator worker thread started.")

    def stop(self):
        """
        Gracefully signals the worker thread to stop processing new jobs and waits
        for it to shut down.
        """
        self.stop_worker = True
        # Wake up worker
        self.queue.put(None)
        if self.worker_thread:
            self.worker_thread.join(timeout=3)
            logger.info("Background orchestrator worker thread stopped.")

    def add_job(self, file_path: str, original_filename: str) -> str:
        """
        Registers a new document processing job into the thread-safe queue.

        Args:
            file_path (str): The path to the uploaded file on disk.
            original_filename (str): The original name of the file provided by the user.

        Returns:
            str: The universally unique identifier (UUID) assigned to the job.
        """
        job_id = str(uuid.uuid4())
        job = {
            "id": job_id,
            "filename": original_filename,
            "filepath": file_path,
            "status": "queued",
            "progress": 0,
            "logs": [f"Job initialized. File: {original_filename}"],
            "report": None,
            "error": None
        }
        
        with self.lock:
            self.jobs[job_id] = job
            
        self.queue.put(job_id)
        logger.info(f"Added job {job_id} for file {original_filename} to the queue.")
        self.start()  # Ensure worker is running
        return job_id

    def get_job_status(self, job_id: str) -> Optional[Dict]:
        """
        Safely retrieves the current status, progress, and logs for a specific job.

        Args:
            job_id (str): The UUID of the job to query.

        Returns:
            Optional[Dict]: A dictionary snapshot of the job's state, or None if not found.
        """
        with self.lock:
            job = self.jobs.get(job_id)
            if job:
                # Return a copy to avoid multithreading issues
                return {
                    "id": job["id"],
                    "filename": job["filename"],
                    "status": job["status"],
                    "progress": job["progress"],
                    "logs": list(job["logs"]),
                    "report": job["report"],
                    "error": job["error"]
                }
        return None

    def list_jobs(self) -> List[Dict]:
        """
        Retrieves a high-level summary of all jobs (current and historical) managed by the orchestrator.

        Returns:
            List[Dict]: A list of job summary dictionaries (omitting verbose logs).
        """
        with self.lock:
            return [
                {
                    "id": j["id"],
                    "filename": j["filename"],
                    "status": j["status"],
                    "progress": j["progress"],
                    "error": j["error"]
                }
                for j in self.jobs.values()
            ]

    def _add_log(self, job_id: str, message: str):
        """
        Thread-safely appends a real-time trace log message to a specific job.

        Args:
            job_id (str): The UUID of the job.
            message (str): The log string to append.
        """
        logger.info(f"[Job {job_id[:8]}] {message}")
        with self.lock:
            if job_id in self.jobs:
                self.jobs[job_id]["logs"].append(message)

    def _update_progress(self, job_id: str, progress: int, status: str = None):
        """
        Thread-safely updates the progress percentage and optionally the status of a job.

        Args:
            job_id (str): The UUID of the job.
            progress (int): The current progress completion percentage (0-100).
            status (str, optional): The new status string (e.g., 'processing', 'completed').
        """
        with self.lock:
            if job_id in self.jobs:
                self.jobs[job_id]["progress"] = progress
                if status:
                    self.jobs[job_id]["status"] = status

    def _worker_loop(self):
        """
        The core background loop that blocks on the queue, retrieves jobs, 
        and delegates them to `_process_job`. Runs continuously until `stop()` is called.
        """
        while not self.stop_worker:
            try:
                # Bounded timeout so we regularly check self.stop_worker
                job_id = self.queue.get(timeout=2)
                if job_id is None:
                    break
                    
                self._process_job(job_id)
                self.queue.task_done()
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Error in orchestrator worker loop: {e}")

    def _process_job(self, job_id: str):
        """
        Executes the full multi-agent pipeline for a single document job.

        Pipeline Stages:
        1. Reads and extracts text from the document.
        2. Chunks the text using `DocumentIngestionAgent`.
        3. For each chunk:
           a. Extracts search queries.
           b. Retrieves web snippets via `SearchRetrievalAgent`.
           c. Compares chunks vs snippets and calculates AI probability via `ComparativeAnalysisAgent`.
        4. Aggregates all data into a final report via `ReportAggregationAgent`.

        Args:
            job_id (str): The UUID of the job to process.
        """
        with self.lock:
            job = self.jobs.get(job_id)
            if not job:
                return
            
        file_path = job["filepath"]
        filename = job["filename"]
        
        self._update_progress(job_id, 0, "processing")
        self._add_log(job_id, f"Processing started for {filename}...")

        try:
            # 1. Extraction Phase
            self._add_log(job_id, "Step 1: Extracting text from document...")
            text = extract_text_from_file(file_path)
            self._add_log(job_id, f"Text successfully extracted. Total characters: {len(text)}")

            # 2. Ingestion & Chunking
            self._add_log(job_id, "Step 2: Partitioning text into semantic chunks...")
            chunks = self.ingestion_agent.chunk_text(text)
            total_chunks = len(chunks)
            self._add_log(job_id, f"Document split into {total_chunks} chunks.")
            
            if total_chunks == 0:
                self._add_log(job_id, "Document is empty. Completing with clean status.")
                report = self.aggregation_agent.aggregate_results(job_id, filename, [], [], [])
                with self.lock:
                    self.jobs[job_id]["report"] = report
                    self.jobs[job_id]["status"] = "completed"
                    self.jobs[job_id]["progress"] = 100
                return

            all_matches = []
            chunk_ai_scores = []
            
            # 3. Iterative Processing of each chunk
            for i, chunk in enumerate(chunks):
                chunk_id = chunk["id"]
                chunk_text = chunk["text"]
                self._add_log(job_id, f"Processing chunk {chunk_id + 1}/{total_chunks}...")

                # 3.1 Extract queries
                self._add_log(job_id, f"Chunk {chunk_id + 1}: Querying Ollama/native rules for semantic keywords...")
                queries = self.ingestion_agent.extract_search_queries(chunk_text)
                self._add_log(job_id, f"Chunk {chunk_id + 1}: Generated search queries: {queries}")

                # 3.2 Web Query (retrieve snippets)
                snippets = []
                for q in queries:
                    self._add_log(job_id, f"Chunk {chunk_id + 1}: Searching public web for '{q}'...")
                    search_results = self.search_agent.search_web(q)
                    snippets.extend(search_results)
                    # Simple delay to respect search engine limits
                    threading.Event().wait(0.5)

                # Remove duplicate snippet URLs for this chunk
                unique_snippets = []
                seen_urls = set()
                for snip in snippets:
                    if snip["url"] not in seen_urls:
                        seen_urls.add(snip["url"])
                        unique_snippets.append(snip)

                if not unique_snippets:
                    self._add_log(job_id, f"Chunk {chunk_id + 1}: No web results returned.")
                    # Update progress
                    progress = int(((i + 1) / total_chunks) * 90) # Save last 10% for aggregation
                    self._update_progress(job_id, progress)
                    continue

                self._add_log(job_id, f"Chunk {chunk_id + 1}: Retrieved {len(unique_snippets)} potential reference web links.")

                # 3.3 Comparative Analysis (cosine similarity & LLM reasoning)
                self._add_log(job_id, f"Chunk {chunk_id + 1}: Running semantic comparison and LLM verification...")
                chunk_matches = self.comparative_agent.process_chunk(chunk_text, unique_snippets)
                
                # Annotate matches with chunk ID
                for match in chunk_matches:
                    match["chunk_id"] = chunk_id
                    all_matches.append(match)
                    self._add_log(job_id, f"⚠️ Plagiarism Match Found: similarity {match['similarity_score']}% from {match['url']}")

                # 3.4 AI Probability Analysis
                self._add_log(job_id, f"Chunk {chunk_id + 1}: Analyzing probability of AI generation...")
                ai_score = self.comparative_agent.analyze_ai_probability(chunk_text)
                chunk_ai_scores.append(ai_score)
                self._add_log(job_id, f"Chunk {chunk_id + 1}: AI Generation Probability: {ai_score}%")

                progress = int(((i + 1) / total_chunks) * 90)
                self._update_progress(job_id, progress)

            # 4. Report Aggregation Phase
            self._add_log(job_id, "Step 4: Compiling overall plagiarism report...")
            report = self.aggregation_agent.aggregate_results(job_id, filename, chunks, all_matches, chunk_ai_scores)
            
            with self.lock:
                self.jobs[job_id]["report"] = report
                self.jobs[job_id]["status"] = "completed"
                self.jobs[job_id]["progress"] = 100
                
            self._add_log(job_id, f"Job finished successfully! Plagiarism Score: {report['overall_plagiarism_score']}%")

        except Exception as ex:
            logger.error(f"Error executing job {job_id}: {ex}", exc_info=True)
            self._add_log(job_id, f"FATAL ERROR during processing: {ex}")
            with self.lock:
                self.jobs[job_id]["status"] = "failed"
                self.jobs[job_id]["error"] = str(ex)
