"""
MODULE NAME: search.py

LAYMEN'S EVALUATION:
This module represents the "Researcher" agent. It takes the search phrases identified by the Ingestion agent and Googles them (well, DuckDuckGoes them) to find real webpages that might contain matching text.

TECHNICAL EVALUATION:
Implements `SearchRetrievalAgent`, a web scraper/search wrapper utilizing the `ddgs` library to anonymously query DuckDuckGo. Includes robust error handling, rate-limit evasion via exponential backoff retries, and input sanitization to avoid HTTP 400 Bad Request errors on overly long queries.

INTERNAL CONNECTIONS:
- Inputs from: `src.agents.orchestrator.PlagiarismOrchestrator` (receives semantic queries extracted by `DocumentIngestionAgent`).
- Outputs to: `src.agents.comparative.ComparativeAnalysisAgent` (provides search results to compare against the original chunk).
"""
import time
import logging
from typing import List, Dict
from ddgs import DDGS

logger = logging.getLogger(__name__)

class SearchRetrievalAgent:
    """
    An agent responsible for conducting live web searches to find potential sources
    of plagiarism using DuckDuckGo.
    """
    def __init__(self, max_results_per_query: int = 3):
        """
        Initializes the SearchRetrievalAgent.

        Args:
            max_results_per_query (int, optional): The maximum number of search results to return
                                                   for a single query string. Defaults to 3.
        """
        self.max_results_per_query = max_results_per_query

    def search_web(self, query: str) -> List[Dict]:
        """
        Executes a live search query on DuckDuckGo and retrieves the top results.

        Implements an exponential backoff retry loop to gracefully handle network
        instability or temporary rate-limiting blocks. Truncates overly long queries
        to prevent HTTP 400 errors.

        Args:
            query (str): The search query string to execute.

        Returns:
            List[Dict]: A list of search result dictionaries containing:
                        - 'title' (str): The title of the webpage.
                        - 'url' (str): The hyperlink to the webpage.
                        - 'snippet' (str): A short preview of the text matched on the page.
        """
        logger.info(f"Searching DuckDuckGo for: '{query}'")
        
        # Simple retry loop with exponential backoff to handle rate limits / network issues
        retries = 3
        delay = 2
        
        for attempt in range(retries):
            try:
                # Limit the query length to prevent HTTP 400 Bad Request
                clean_query = query[:150].strip()
                if not clean_query:
                    return []
                    
                results = []
                with DDGS() as ddgs:
                    # text() retrieves text search results
                    ddgs_results = ddgs.text(clean_query, max_results=self.max_results_per_query)
                    
                    if ddgs_results:
                        for r in ddgs_results:
                            results.append({
                                "title": r.get("title", ""),
                                "url": r.get("href", ""),
                                "snippet": r.get("body", "")
                            })
                return results
                
            except Exception as e:
                logger.warning(f"DuckDuckGo search attempt {attempt + 1} failed: {e}")
                if attempt < retries - 1:
                    time.sleep(delay)
                    delay *= 2
                else:
                    logger.error(f"DuckDuckGo search failed after {retries} attempts.")
                    
        return []
