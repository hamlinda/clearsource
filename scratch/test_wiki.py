import sys
import os
import json
import logging
sys.path.append(os.getcwd())
from src.agents.search import SearchRetrievalAgent
from src.agents.comparative import ComparativeAnalysisAgent

logging.basicConfig(level=logging.INFO)

wiki_text = "Python is a high-level, general-purpose programming language. Its design philosophy emphasizes code readability with the use of significant indentation."

print("1. Testing Search Agent")
search_agent = SearchRetrievalAgent(max_results_per_query=3)
snippets = search_agent.search_web("Python is a high-level general-purpose programming language")
print(f"Snippets found: {len(snippets)}")
for s in snippets:
    print(f" - {s['title']}: {s['snippet'][:100]}...")

print("\n2. Testing Comparative Agent")
comparative_agent = ComparativeAnalysisAgent(
    ollama_url="http://localhost:11434",
    compare_model="gemma3:latest",
    embed_model="nomic-embed-text:latest",
    min_similarity_threshold=0.60
)
matches = comparative_agent.process_chunk(wiki_text, snippets)
print(f"Matches found: {len(matches)}")
print(json.dumps(matches, indent=2))
