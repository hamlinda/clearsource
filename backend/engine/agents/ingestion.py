"""
MODULE NAME: ingestion.py

LAYMEN'S EVALUATION:
This module represents the "Reader" agent. It takes a large document, cuts it up into smaller, overlapping paragraphs (so we don't miss context at the edges), and asks the local AI to identify the most important search phrases from each paragraph to use later in our web searches.

TECHNICAL EVALUATION:
Implements `DocumentIngestionAgent`, responsible for text chunking and semantic query extraction. Chunking is done via word boundaries with configurable overlap to preserve contextual continuity. Query extraction is performed by prompting a local LLM via Ollama to generate highly targeted search strings, with a robust fallback to regex-based native sentence extraction if the LLM is unavailable or fails.

INTERNAL CONNECTIONS:
- Inputs from: `src.agents.orchestrator.PlagiarismOrchestrator`
- Outputs to: `src.agents.search.SearchAgent` (via orchestrator pipeline).
"""
import re
import requests
import logging
from typing import List, Dict

logger = logging.getLogger(__name__)

class DocumentIngestionAgent:
    """
    An agent responsible for breaking down large documents into manageable chunks
    and extracting optimized search queries from those chunks.
    """
    def __init__(self, ollama_url: str, model_name: str):
        """
        Initializes the ingestion agent.

        Args:
            ollama_url (str): The base URL for the local Ollama instance.
            model_name (str): The name of the LLM model to use for query extraction.
        """
        self.ollama_url = ollama_url
        self.model_name = model_name

    def chunk_text(self, text: str, chunk_size: int = 150, overlap: int = 50) -> List[Dict]:
        """
        Splits raw text into overlapping semantic word-count chunks.

        Cleans up whitespace and splits by words. Overlapping ensures that matches
        spanning across chunk boundaries are not missed.

        Args:
            text (str): The raw input string to be chunked.
            chunk_size (int, optional): The maximum number of words per chunk. Defaults to 150.
            overlap (int, optional): The number of words to overlap between consecutive chunks. Defaults to 50.

        Returns:
            List[Dict]: A list of dictionaries representing the chunks. Each dict contains:
                        - 'id' (int): A zero-indexed sequential identifier.
                        - 'text' (str): The extracted string chunk.
        """
        # Clean up whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        words = text.split(' ')
        
        if not words or words == ['']:
            return []

        chunks = []
        idx = 0
        chunk_id = 0
        
        while idx < len(words):
            chunk_words = words[idx : idx + chunk_size]
            chunk_text = " ".join(chunk_words)
            chunks.append({
                "id": chunk_id,
                "text": chunk_text
            })
            chunk_id += 1
            idx += (chunk_size - overlap)
            
            # Prevent infinite loop if overlap is too large or chunk_size is too small
            if chunk_size <= overlap:
                break
                
        return chunks

    def extract_search_queries(self, chunk_text: str) -> List[str]:
        """
        Asks the configured LLM to extract search-optimized key phrases from a text chunk.

        The LLM is prompted to pull out 2-3 distinct semantic phrases suitable for
        web searching. If the LLM request fails or times out, it gracefully falls back
        to a native regex-based sentence extraction, returning the longest sentences.

        Args:
            chunk_text (str): The text chunk from which to extract queries.

        Returns:
            List[str]: A list of clean, search-optimized query strings.
        """
        prompt = (
            f"Analyze the following text chunk and extract 2 or 3 distinct, key semantic phrases "
            f"that would be most effective as search queries to find matching or similar documents on the web. "
            f"Provide ONLY the extracted queries, one per line. Do not write any explanations or bullet points.\n\n"
            f"Text:\n\"\"\"{chunk_text}\"\"\""
        )
        
        try:
            response = requests.post(
                f"{self.ollama_url}/api/generate",
                json={
                    "model": self.model_name,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.2
                    }
                },
                timeout=15
            )
            if response.status_code == 200:
                result = response.json()
                raw_queries = result.get("response", "").strip().split("\n")
                queries = []
                for q in raw_queries:
                    # Clean queries (remove numbers, quotes, dashes)
                    q_clean = re.sub(r'^[\d\.\-\*\s]+', '', q).strip()
                    q_clean = q_clean.replace('"', '').replace("'", "")
                    if q_clean and len(q_clean) > 10:  # Ignore trivial queries
                        queries.append(q_clean)
                if queries:
                    return queries[:3]
        except Exception as e:
            logger.warning(f"Ollama query extraction failed, using fallback: {e}")

        # Fallback: Extract longest sentences as queries
        sentences = re.split(r'(?<!\w\.\w.)(?<![A-Z][a-z]\.)(?<=\.|\?)\s', chunk_text)
        # Filter sentences by word count
        valid_sentences = [s.strip() for s in sentences if len(s.split()) > 5]
        # Sort by length descending and take top 2
        valid_sentences.sort(key=lambda s: len(s), reverse=True)
        return valid_sentences[:2]
