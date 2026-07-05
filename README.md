# Networked Plagiarism Detection Service (No Docker)

A privacy-preserving, local-first plagiarism detection service powered by a multi-agent system. The backend is written in Python (Flask) and integrates with a networked Ollama instance to perform semantic text chunking, keyword search generation, embedding comparison, and LLM plagiarism reasoning. Web reference searches are executed natively via the `duckduckgo-search` library, eliminating the need for Docker or containerized search engine services.

---

## Features & Multi-Agent Architecture

The service leverages a class-based multi-agent workflow that coordinates sequentially to analyze documents:

1. **Document Ingestion Agent** (`src/agents/ingestion.py`): Chunk documents into overlapping semantic blocks (default: 150 words with 50 words overlap) and query the Ollama model (or apply native sentence fallback rules) to extract distinct search-optimized key phrases.
2. **Search & Retrieval Agent** (`src/agents/search.py`): Queries the DuckDuckGo search library `DDGS` to retrieve web page snippets, titles, and reference URLs for similarity checking.
3. **Comparative Analysis Agent** (`src/agents/comparative.py`):
   - Computes semantic embeddings for text chunks and search snippets using Ollama's embeddings endpoint (default: `nomic-embed-text:latest`).
   - Pre-filters candidates by computing cosine similarity scores.
   - Prompts the LLM (default: `gemma3:latest`) to analyze the remaining high-similarity candidates, calculating a plagiarism confidence percentage and isolating copied text.
4. **Report Aggregation Agent** (`src/agents/aggregation.py`): Compiles findings into a master report and exports it in JSON, Markdown, and CSV formats.
5. **Orchestrator** (`src/agents/orchestrator.py`): Manages the task processing queue, handles worker threads safely, and records active logs.

---

## Setup & Execution

### Prerequisites
- **Python 3.14.x** (or Python 3.10+)
- **Ollama**: Ensure Ollama is installed on the host or a networked machine.
  - Pull the required models:
    ```bash
    ollama pull nomic-embed-text:latest
    ollama pull gemma3:latest
    ```

### Configuration
Configure your local network environment by editing the `.env` file:
```ini
# FastAPI/Flask server host and port
API_HOST=127.0.0.1
API_PORT=8000

# Networked Ollama endpoint (change localhost to local IP if hosted on another subnet node)
OLLAMA_BASE_URL=http://localhost:11434

# Models configured in Ollama
OLLAMA_MODEL_INGEST=gemma3:latest
OLLAMA_MODEL_COMPARE=gemma3:latest
OLLAMA_MODEL_EMBED=nomic-embed-text:latest
```

### Running the Service
Use the provided startup and shutdown scripts to control the application background server:

```bash
# Start the service (installs packages, sets up venv, launches server in background)
./start.sh

# Stop the service gracefully
./shutdown.sh
```

Once running, navigate your web browser to **`http://127.0.0.1:8000`** to access the dashboard.

---

## Use Cases

### 1. Ingesting Research Papers or Essays (PDF/DOCX/TXT)
- **Action**: Drag and drop or browse files through the **Ingest Documents** zone.
- **Workflow**:
  - The Ingestion Agent extracts text from file formats (supporting `.pdf`, `.docx`, `.txt`, `.md`, `.py`).
  - Text is chunked and query keywords are fed to DuckDuckGo to match snippets.
  - The job shows up in the **Active & Historical Jobs** sidebar showing the live status.

### 2. Multi-Agent Tracing (Logs View)
- **Action**: Click on any processing or queued job in the list.
- **Workflow**:
  - Open the **Live Execution Log** tab.
  - The progress terminal displays the multi-agent queue processing, showing exactly which chunk is querying DuckDuckGo, which snippets are found, and matches identified by the Comparative Agent.

### 3. Reviewing Plagiarism Matches (Similarity Report View)
- **Action**: Once a job shows `completed`, click on the **Similarity Report** tab.
- **Workflow**:
  - View the overall similarity score circle (color-coded by risk).
  - Inspect the **Identified Sources** table showing titles, URLs, maximum similarity, and match count.
  - Scroll through **Detailed Matching Segments** to see exact side-by-side matches highlighting text extracted from the source documents.

### 4. Exporting Reports
- **Action**: Scroll to the bottom of the **Similarity Report** view.
- **Workflow**:
  - Export data in **JSON**, **Markdown**, or **CSV** format for custom reporting, spreadsheets, or submission verification systems.
