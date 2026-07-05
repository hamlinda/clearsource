"""
MODULE NAME: comparative.py

LAYMEN'S EVALUATION:
This module represents the "Detective" agent. It takes the original text from the user's document and compares it side-by-side with the search results found on the web. It uses math (vector embeddings) to quickly toss out irrelevant web pages, and then uses the AI to carefully read the remaining pages to decide if the text was actually copied, paraphrased, or if it's just a coincidence. It also checks if the text looks like it was written by an AI.

TECHNICAL EVALUATION:
Implements `ComparativeAnalysisAgent`, which performs a dual-pass evaluation pipeline. Pass 1 utilizes `nomic-embed-text` to generate dense vector embeddings of both the source chunk and the retrieved web snippets, calculating cosine similarity as a high-speed pre-filter. Pass 2 delegates to the `gemma3` LLM via structured JSON prompting to perform deep semantic comparison and categorize plagiarism types (Exact, Paraphrased). It also houses the `analyze_ai_probability` heuristic reasoning.

INTERNAL CONNECTIONS:
- Inputs from: `src.agents.search.SearchRetrievalAgent` (search results) and `src.agents.ingestion.DocumentIngestionAgent` (source chunk text).
- Outputs to: `src.agents.orchestrator.PlagiarismOrchestrator` (returns verified matches and AI scores for aggregation).
"""
import math
import json
import logging
import requests
import numpy as np
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

class ComparativeAnalysisAgent:
    """
    An agent responsible for deeply comparing original document chunks against
    web search snippets to detect plagiarism and evaluate AI-generation probability.
    """
    def __init__(self, ollama_url: str, compare_model: str, embed_model: str, min_similarity_threshold: float = 0.40):
        """
        Initializes the ComparativeAnalysisAgent.

        Args:
            ollama_url (str): The base URL for the local Ollama instance.
            compare_model (str): The LLM model name used for deep semantic text comparison.
            embed_model (str): The embedding model name used for high-speed vector similarity.
            min_similarity_threshold (float, optional): The minimum cosine similarity score (0.0 to 1.0) 
                                                        required for a snippet to pass the pre-filter. Defaults to 0.40.
        """
        self.ollama_url = ollama_url
        self.compare_model = compare_model
        self.embed_model = embed_model
        self.min_similarity_threshold = min_similarity_threshold

    def get_embedding(self, text: str) -> Optional[List[float]]:
        """
        Retrieves a dense vector embedding for a given string of text from the Ollama API.

        Args:
            text (str): The text string to embed.

        Returns:
            Optional[List[float]]: A high-dimensional list of floats representing the semantic 
                                   vector of the text, or None if the API call fails.
        """
        try:
            response = requests.post(
                f"{self.ollama_url}/api/embeddings",
                json={
                    "model": self.embed_model,
                    "prompt": text
                },
                timeout=15
            )
            if response.status_code == 200:
                return response.json().get("embedding")
        except Exception as e:
            logger.error(f"Error fetching embedding from Ollama: {e}")
        return None

    def calculate_cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """
        Computes the cosine similarity between two vector embeddings.

        Cosine similarity measures the cosine of the angle between two multi-dimensional 
        vectors, indicating their orientation similarity regardless of magnitude.

        Args:
            vec1 (List[float]): The first embedding vector.
            vec2 (List[float]): The second embedding vector.

        Returns:
            float: The cosine similarity score, ranging from -1.0 (opposite) to 1.0 (identical).
                   Returns 0.0 if either vector has a zero magnitude.
        """
        v1 = np.array(vec1)
        v2 = np.array(vec2)
        norm1 = np.linalg.norm(v1)
        norm2 = np.linalg.norm(v2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return float(np.dot(v1, v2) / (norm1 * norm2))

    def analyze_similarity(self, chunk_text: str, snippet: Dict) -> Dict:
        """
        Uses LLM reasoning to deeply compare a document chunk against a search snippet.

        Constructs a strictly typed prompt instructing the LLM to output a JSON object
        evaluating the presence of plagiarism, the specific type (Exact Copy, Paraphrased, None), 
        and extracting the matching segment.

        Args:
            chunk_text (str): The original text chunk from the user's document.
            snippet (Dict): A dictionary representing a single web search result (title, url, snippet).

        Returns:
            Dict: A comprehensive analysis dictionary containing flags for plagiarism, similarity score,
                  the extracted matched segment, and the source URL/title.
        """
        prompt = (
            f"Analyze the relationship between the original text chunk and the retrieved web snippet. "
            f"Determine if the original text plagiarism exists (exact copying or paraphrasing without credit).\n\n"
            f"Original Text Chunk:\n\"\"\"{chunk_text}\"\"\"\n\n"
            f"Web Snippet:\n\"\"\"{snippet['snippet']}\"\"\"\n\n"
            f"You must return the analysis ONLY as a valid JSON object. Do not wrap in markdown code blocks or add explanations. "
            f"The JSON object must have exactly these keys:\n"
            f'{{\n'
            f'  "is_plagiarized": true/false,\n'
            f'  "plagiarism_type": "Exact Copy" / "Paraphrased" / "None",\n'
            f'  "similarity_score": 85, // integer percentage 0 to 100\n'
            f'  "matched_segment": "exact copied segment or paraphrased text matching the original"\n'
            f'}}'
        )

        try:
            response = requests.post(
                f"{self.ollama_url}/api/generate",
                json={
                    "model": self.compare_model,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json",
                    "options": {
                        "temperature": 0.0
                    }
                },
                timeout=25
            )
            
            if response.status_code == 200:
                raw_text = response.json().get("response", "").strip()
                # Clean up any potential markdown wrap
                if raw_text.startswith("```"):
                    raw_text = raw_text.split("```")[1]
                    if raw_text.startswith("json"):
                        raw_text = raw_text[4:]
                raw_text = raw_text.strip()
                
                try:
                    data = json.loads(raw_text)
                    return {
                        "is_plagiarized": bool(data.get("is_plagiarized", False)),
                        "plagiarism_type": data.get("plagiarism_type", "None"),
                        "similarity_score": int(data.get("similarity_score", 0)),
                        "matched_segment": data.get("matched_segment", ""),
                        "url": snippet["url"],
                        "title": snippet["title"]
                    }
                except Exception as je:
                    logger.warning(f"Failed to parse comparative LLM JSON: {je}. Raw: {raw_text}")
        except Exception as e:
            logger.error(f"Error in LLM comparative analysis: {e}")

        # Fallback to math similarity if LLM fails or returns unparsable results
        return {
            "is_plagiarized": False,
            "plagiarism_type": "None",
            "similarity_score": 0,
            "matched_segment": "",
            "url": snippet["url"],
            "title": snippet["title"]
        }

    def process_chunk(self, chunk_text: str, search_snippets: List[Dict]) -> List[Dict]:
        """
        Processes a single original text chunk against a list of retrieved web snippets.

        Pipeline:
        1. Generates an embedding for the original chunk.
        2. Iterates through search snippets, generating an embedding for each.
        3. Calculates cosine similarity. If the score is below `min_similarity_threshold`, the snippet is discarded.
        4. Snippets that pass the threshold are sent to the LLM (`analyze_similarity`) for rigorous verification.

        Args:
            chunk_text (str): The raw text of the document chunk.
            search_snippets (List[Dict]): A list of DuckDuckGo search result dictionaries.

        Returns:
            List[Dict]: A filtered and LLM-verified list of confirmed plagiarism matches.
        """
        chunk_embedding = self.get_embedding(chunk_text)
        if not chunk_embedding:
            return []

        matches = []
        for snippet in search_snippets:
            snippet_text = snippet.get("snippet", "")
            if not snippet_text:
                continue

            snippet_embedding = self.get_embedding(snippet_text)
            if not snippet_embedding:
                continue

            cosine_sim = self.calculate_cosine_similarity(chunk_embedding, snippet_embedding)
            
            # Pre-filter using embedding similarity
            if cosine_sim >= self.min_similarity_threshold:
                logger.info(f"High embedding similarity ({cosine_sim:.2f}) found with URL: {snippet['url']}")
                analysis = self.analyze_similarity(chunk_text, snippet)
                
                # Make sure similarity_score is at least somewhat aligned with embedding similarity
                if not analysis["similarity_score"] and cosine_sim > 0.70:
                    analysis["similarity_score"] = int(cosine_sim * 100)
                    analysis["is_plagiarized"] = True
                    analysis["plagiarism_type"] = "Paraphrased"

                if analysis["is_plagiarized"] or analysis["similarity_score"] > 20:
                    analysis["embedding_similarity"] = cosine_sim
                    matches.append(analysis)
                    
        return matches

    def analyze_ai_probability(self, chunk_text: str) -> int:
        """
        Uses LLM reasoning to estimate the probability that the text chunk was AI-generated.

        The LLM is prompted to look for structural hallmarks of AI generation, such as 
        highly uniform sentence lengths and predictable vocabulary choices.

        Args:
            chunk_text (str): The text chunk to evaluate.

        Returns:
            int: An estimated probability score between 0 and 100 indicating the likelihood of AI authorship.
        """
        prompt = (
            f"Analyze the following text chunk for signs of AI generation. "
            f"Look for typical AI patterns such as highly uniform sentence lengths, predictable vocabulary, "
            f"lack of human idiosyncrasies, and overly formulaic structures.\n\n"
            f"Text:\n\"\"\"{chunk_text}\"\"\"\n\n"
            f"You must return the analysis ONLY as a valid JSON object. Do not wrap in markdown code blocks or add explanations. "
            f"The JSON object must have exactly these keys:\n"
            f'{{\n'
            f'  "ai_probability_score": 85 // integer percentage 0 to 100\n'
            f'}}'
        )

        try:
            response = requests.post(
                f"{self.ollama_url}/api/generate",
                json={
                    "model": self.compare_model,
                    "prompt": prompt,
                    "stream": False,
                    "format": "json",
                    "options": {
                        "temperature": 0.1
                    }
                },
                timeout=20
            )
            
            if response.status_code == 200:
                raw_text = response.json().get("response", "").strip()
                try:
                    data = json.loads(raw_text)
                    return int(data.get("ai_probability_score", 0))
                except Exception as je:
                    logger.warning(f"Failed to parse AI probability LLM JSON: {je}. Raw: {raw_text}")
        except Exception as e:
            logger.error(f"Error in LLM AI probability analysis: {e}")

        return 0
