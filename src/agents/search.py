import time
import logging
from typing import List, Dict
from ddgs import DDGS

logger = logging.getLogger(__name__)

class SearchRetrievalAgent:
    def __init__(self, max_results_per_query: int = 3):
        self.max_results_per_query = max_results_per_query

    def search_web(self, query: str) -> List[Dict]:
        """
        Executes a search query using duckduckgo-search and retrieves results.
        Returns a list of dicts: [{"title": "...", "url": "...", "snippet": "..."}]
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
