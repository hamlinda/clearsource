# Networked Plagiarism Detection Service: Multi-Agent Architecture (No Docker)

## System Overview
This document outlines the architecture for a privacy-preserving plagiarism detection service. The system leverages an agentic framework querying large language models via a networked Ollama instance. It is designed to process multiple application payloads iteratively, routing custom API requests across the local subnet. By utilizing native Python search libraries, this architecture eliminates the need for Docker or containerized dependencies. The service evaluates uploaded files sequentially, generating a comprehensive, scaled report containing plagiarism scores and reference links.

## Core Components & Tech Stack
| Component | Technology | Description |
|---|---|---|
| LLM Backend | Networked Ollama | Provides inference for natural language understanding hosted on a dedicated local network node. |
| Orchestration | Python (CrewAI / LangChain) | Manages the multi-agent workflow and asynchronous task queuing over the local subnet. |
| Search Backend | Python `duckduckgo-search` | Native Python library to query the web for reference links and snippets without requiring API keys or Docker. |
| API Service | FastAPI (Python) | Exposes ingestion endpoints to load multiple applications and files into the queue. |
| Output Format | JSON / CSV / Markdown | Scaled reporting format aggregating scores across multiple iterations and batches. |

## Agent Definitions
| Agent Role | Primary Function | Ollama Model Profile | Key Outputs |
|---|---|---|---|
| **Document Ingestion Agent** | Iterates through applications, chunking text and extracting key semantic phrases. | `phi3` or `mistral` | Document ID, Semantic Text Chunks, Search Queries |
| **Search & Retrieval Agent** | Interfaces with native Python search tools (e.g., DDGS) to query extracted phrases against the public web. | N/A (Tool-driven) | List of Reference URLs, Source Snippets |
| **Comparative Analysis Agent** | Compares original chunks against retrieved snippets using embedding distances and LLM semantics. | `llama3` & `nomic-embed-text` | Similarity Score (0-100%), Plagiarism Probability |
| **Report Aggregation Agent** | Compiles findings into the final expansive report, mapping scores to reference links. | `mistral` | Scaled Report File (JSON/CSV/MD) |

## Workflow Iteration
| Step | Action | Description |
|---|---|---|
| 1 | **Batch Load** | The API receives multiple document payloads; Orchestrator queues them for processing. |
| 2 | **Chunk & Extract** | Ingestion Agent breaks documents into tokens and extracts search-optimized n-grams. |
| 3 | **Web Query** | Retrieval Agent executes queries via the native Python search package and parses returned snippets. |
| 4 | **Score Generation** | Analysis Agent calculates cosine similarity and prompts the network LLM for a confidence score. |
| 5 | **Report Compilation** | Aggregation Agent appends the score, matching segments, and URL references to the scaled report. |

## Network Setup & Execution Instructions
| Step | Configuration | Details |
|---|---|---|
| 1 | **Dependencies** | Install required packages natively: `pip install duckduckgo-search langchain-community crewai requests python-dotenv` |
| 2 | **Ollama Host Configuration** | Ensure the host machine running Ollama has `OLLAMA_HOST=0.0.0.0` configured in its environment variables. |
| 3 | **Firewall Hardening** | Verify port `11434` is open on the Ollama host machine to allow custom API requests strictly from the local subnet. |
| 4 | **Environment Variables** | Define `OLLAMA_BASE_URL` in the client `.env` file pointing to the target machine's local IP (e.g., `OLLAMA_BASE_URL=http://192.168.x.x:11434`). |
| 5 | **Service Initialization** | Execute the Python orchestration service to begin tailing the ingest queue and writing to the master report file. |s