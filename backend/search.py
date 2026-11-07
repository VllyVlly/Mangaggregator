from ddgs import DDGS
import requests
from bs4 import BeautifulSoup

MAX_RESULTS = 10

def search_web(query, max_results=10):
    with DDGS(timeout=20) as ddgs:
        results = ddgs.text(
            query,
            max_results=max_results
        )

    return [
        {
            "title": item.get("title"),
            "url": item.get("href"),
            "description": item.get("body")
        }
        for item in results
    ]

