# Networked Plagiarism Detection Service: Multi-Agent Architecture

## System Overview
This document outlines the architecture for a privacy-preserving plagiarism detection service. The system leverages an agentic framework querying large language models via a networked Ollama instance. It is designed to process multiple application payloads iteratively, routing custom API requests across the local subnet between Windows 11 and Linux systems. The service evaluates uploaded files sequentially, generating a comprehensive, scaled report containing plagiarism scores and reference links.

## Core Components & Tech Stack
| Component | Technology | Description |
|---|---|---|
| LLM Backend | Networked Ollama | Provides inference for natural language understanding hosted on a dedicated local network node. |
| Orchestration | Python (CrewAI / LangChain) | Manages the multi-agent workflow and asynchronous task queuing over the local subnet. |
| Search Backend | SearxNG (Docker) | Privacy-respecting metasearch engine to retrieve web reference links for similarity checking. |
| API Service | FastAPI (Python) | Exposes ingestion endpoints to load multiple applications and files into the queue. |
| Output Format | JSON / CSV / Markdown | Scaled reporting format aggregating scores across multiple iterations and batches. |

## Agent Definitions
| Agent Role | Primary Function | Ollama Model Profile | Key Outputs |
|---|---|---|---|
| **Document Ingestion Agent** | Iterates through applications, chunking text and extracting key semantic phrases. | `phi3` or `mistral` | Document ID, Semantic Text Chunks, Search Queries |
| **Search & Retrieval Agent** | Interfaces with local SearxNG to query extracted phrases against the public web. | N/A (Tool-driven) | List of Reference URLs, Source Snippets |
| **Comparative Analysis Agent** | Compares original chunks against retrieved snippets using embedding distances and LLM semantics. | `llama3` & `nomic-embed-text` | Similarity Score (0-100%), Plagiarism Probability |
| **Report Aggregation Agent** | Compiles findings into the final expansive report, mapping scores to reference links. | `mistral` | Scaled Report File (JSON/CSV/MD) |

## Workflow Iteration
| Step | Action | Description |
|---|---|---|
| 1 | **Batch Load** | The API receives multiple document payloads; Orchestrator queues them for processing. |
| 2 | **Chunk & Extract** | Ingestion Agent breaks documents into tokens and extracts search-optimized n-grams. |
| 3 | **Web Query** | Retrieval Agent executes asynchronous queries for n-grams and parses returned snippets. |
| 4 | **Score Generation** | Analysis Agent calculates cosine similarity and prompts the network LLM for a confidence score. |
| 5 | **Report Compilation** | Aggregation Agent appends the score, matching segments, and URL references to the scaled report. |

## Network Setup & Execution Instructions
| Step | Configuration | Details |
|---|---|---|
| 1 | **Ollama Host Configuration** | Ensure the host machine running Ollama has `OLLAMA_HOST=0.0.0.0` configured in its environment. |
| 2 | **Firewall Hardening** | Verify port `11434` is open on the host machine to allow custom API requests strictly from the local subnet. |
| 3 | **Environment Variables** | Define `OLLAMA_BASE_URL` in the client `.env` file pointing to the target machine's local IP (e.g., `http://192.168.x.x:11434`). |
| 4 | **Service Initialization** | Execute the Python orchestration service to begin tailing the ingest queue and writing to the master report file. |
