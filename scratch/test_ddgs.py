import logging
from ddgs import DDGS
logging.basicConfig(level=logging.INFO)
with DDGS() as ddgs:
    res = list(ddgs.text("quicksort algorithm", max_results=3, backend="html"))
    print("html:", len(res))
    res2 = list(ddgs.text("quicksort algorithm", max_results=3, backend="lite"))
    print("lite:", len(res2))
