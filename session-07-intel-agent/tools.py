import json
import urllib.parse
import feedparser
import requests

# --- SECURITY BOUNDARIES (Defense outside the LLM) ---
ALLOWED_DOMAINS = {
    "export.arxiv.org",
    "huggingface.co",
    "api.github.com",
    "news.google.com",
}
HTTP_TIMEOUT = 10
MAX_TEXT_LEN = 400
HEADERS = {"User-Agent": "ai-security-intel-agent/1.0"}


def _safe_get(url: str) -> requests.Response:
    """Enforces domain allowlist and strict timeout before any outbound request."""
    host = urllib.parse.urlparse(url).hostname
    if host not in ALLOWED_DOMAINS:
        raise ValueError(f"Blocked outbound request to unapproved domain: {host}")
    resp = requests.get(url, headers=HEADERS, timeout=HTTP_TIMEOUT)
    resp.raise_for_status()
    return resp


def _truncate(text: str, limit: int = MAX_TEXT_LEN) -> str:
    clean = " ".join((text or "").split())
    return clean[:limit] + ("..." if len(clean) > limit else "")


def fetch_arxiv_security(max_results: int = 5) -> list[dict]:
    """Tool 1: Latest AI / LLM / Agent security papers from ArXiv."""
    max_results = min(max_results, 10)
    query = urllib.parse.quote('all:("prompt injection" OR "LLM security" OR "AI agent" OR "MCP") AND (cat:cs.CR OR cat:cs.AI)')
    url = f"https://export.arxiv.org/api/query?search_query={query}&sortBy=submittedDate&sortOrder=descending&max_results={max_results}"
    resp = _safe_get(url)
    feed = feedparser.parse(resp.text)
    return [
        {
            "source": "arxiv",
            "title": _truncate(e.get("title", ""), 160),
            "published": e.get("published", "")[:10],
            "url": e.get("link", ""),
            "summary": _truncate(e.get("summary", "")),
        }
        for e in feed.entries
    ]


def fetch_hf_trending(max_results: int = 5) -> list[dict]:
    """Tool 2: Trending / recently active models on Hugging Face."""
    max_results = min(max_results, 10)
    url = f"https://huggingface.co/api/models?sort=trendingScore&direction=-1&limit={max_results}"
    data = _safe_get(url).json()
    return [
        {
            "source": "huggingface",
            "model_id": m.get("id", ""),
            "pipeline_tag": m.get("pipeline_tag", "unknown"),
            "likes": m.get("likes", 0),
            "downloads": m.get("downloads", 0),
            "url": f"https://huggingface.co/{m.get('id', '')}",
        }
        for m in data
    ]


def fetch_github_ai_sec(max_results: int = 5) -> list[dict]:
    """Tool 3: Recently updated MCP & AI security repos on GitHub."""
    max_results = min(max_results, 10)
    q = urllib.parse.quote("mcp security OR llm red team OR prompt injection")
    url = f"https://api.github.com/search/repositories?q={q}&sort=updated&order=desc&per_page={max_results}"
    items = _safe_get(url).json().get("items", [])
    return [
        {
            "source": "github",
            "repo": r.get("full_name", ""),
            "stars": r.get("stargazers_count", 0),
            "updated": (r.get("updated_at") or "")[:10],
            "url": r.get("html_url", ""),
            "description": _truncate(r.get("description", "")),
        }
        for r in items
    ]


def fetch_x_ai_pulse(max_results: int = 5) -> list[dict]:
    """Tool 4: Trending AI / AI-security X posts via bounded Google News RSS (site:x.com)."""
    max_results = min(max_results, 10)
    q = urllib.parse.quote('site:x.com ("AI security" OR "prompt injection" OR "MCP" OR "new AI model") when:2d')
    url = f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"
    resp = _safe_get(url)
    feed = feedparser.parse(resp.text)
    return [
        {
            "source": "x_pulse",
            "title": _truncate(e.get("title", ""), 180),
            "published": e.get("published", ""),
            "url": e.get("link", ""),
        }
        for e in feed.entries[:max_results]
    ]


def collect_all_intel() -> dict:
    """Runs all 4 bounded tools and returns a structured intel bundle."""
    return {
        "arxiv": fetch_arxiv_security(5),
        "huggingface": fetch_hf_trending(5),
        "github": fetch_github_ai_sec(5),
        "x_pulse": fetch_x_ai_pulse(5),
    }


if __name__ == "__main__":
    bundle = collect_all_intel()
    for source, items in bundle.items():
        print(f"\n=== {source.upper()} ({len(items)} items) ===")
        for i, item in enumerate(items, 1):
            label = item.get("title") or item.get("model_id") or item.get("repo")
            print(f"  {i}. {label}")
    with open("latest_intel.json", "w", encoding="utf-8") as f:
        json.dump(bundle, f, indent=2)
    print("\nSaved full structured output to latest_intel.json")
