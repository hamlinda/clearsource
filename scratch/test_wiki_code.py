import sys
import os
import logging
sys.path.append(os.getcwd())
from src.agents.search import SearchRetrievalAgent
from src.agents.ingestion import DocumentIngestionAgent

logging.basicConfig(level=logging.INFO)

code_text = """def quicksort(arr):
    if len(arr) <= 1:
        return arr
    pivot = arr[len(arr) // 2]
    left = [x for x in arr if x < pivot]
    middle = [x for x in arr if x == pivot]
    right = [x for x in arr if x > pivot]
    return quicksort(left) + middle + quicksort(right)"""

ingestion = DocumentIngestionAgent("http://localhost:11434", "gemma3:latest")
queries = ingestion.extract_search_queries(code_text)
print("Queries:", queries)

search_agent = SearchRetrievalAgent(max_results_per_query=3)
for q in queries:
    snippets = search_agent.search_web(q)
    print(f"Snippets for '{q}': {len(snippets)}")
