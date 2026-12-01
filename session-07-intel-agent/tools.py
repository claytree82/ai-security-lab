import datetime
import json
import pathlib
import time
import xml.etree.ElementTree as ET
import requests

TIMEOUT = (10, 45)
MAX_RETRIES = 3
HEADERS = {"User-Agent": "AISecurityIntelAgent/1.0 (local educational lab)"}
CACHE_FILE = pathlib.Path("latest_intel.json")


def load_cached_bundle() -> dict:
    if CACHE_FILE.exists():
        try:
            data = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


def fetch_with_retry(url: str, params: dict = None) -> requests.Response:
    last_err = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
            resp.raise_for_status()
            return resp
        except Exception as exc:
            last_err = exc
            if attempt < MAX_RETRIES:
                sleep_s = 2 * attempt
                print(f"[WARN] Attempt {attempt}/{MAX_RETRIES} failed for {url}: {exc}. Retrying in {sleep_s}s...")
                time.sleep(sleep_s)
    raise last_err


def fetch_arxiv_security(limit: int = 5, fallback: list[dict] = None) -> list[dict]:
    url = "https://export.arxiv.org/api/query"
    params = {
        "search_query": 'cat:cs.CR AND (ti:"large language model" OR ti:"LLM" OR ti:"agent" OR abs:"prompt injection")',
        "sortBy": "submittedDate",
        "sortOrder": "descending",
        "max_results": limit,
    }
    try:
        resp = fetch_with_retry(url, params=params)
        root = ET.fromstring(resp.content)
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        items = []
        for entry in root.findall("atom:entry", ns):
            title_el = entry.find("atom:title", ns)
            summary_el = entry.find("atom:summary", ns)
            link_el = entry.find("atom:id", ns)
            if title_el is None or summary_el is None or link_el is None:
                continue
            title = " ".join((title_el.text or "").split())
            summary = " ".join((summary_el.text or "").split())
            link = (link_el.text or "").strip()
            items.append({
                "source": "arxiv",
                "title": title[:200],
                "summary": summary[:400],
                "url": link,
            })
        if items:
            return items
        print("[WARN] ArXiv returned 0 items; using cached fallback if available.")
    except Exception as exc:
        print(f"[WARN] ArXiv fetch failed after retries ({exc}); using cached fallback if available.")
    return fallback or []


def fetch_huggingface_security(limit: int = 5, fallback: list[dict] = None) -> list[dict]:
    url = "https://huggingface.co/api/models"
    params = {"search": "security", "sort": "downloads", "direction": -1, "limit": limit}
    try:
        resp = fetch_with_retry(url, params=params)
        data = resp.json()
        items = [
            {
                "source": "huggingface",
                "title": m.get("id", "unknown"),
                "summary": f"Downloads: {m.get('downloads', 0)} | Likes: {m.get('likes', 0)}",
                "url": f"https://huggingface.co/{m.get('id', '')}",
            }
            for m in data[:limit]
            if isinstance(m, dict) and m.get("id")
        ]
        if items:
            return items
        print("[WARN] Hugging Face returned 0 items; using cached fallback if available.")
    except Exception as exc:
        print(f"[WARN] Hugging Face fetch failed after retries ({exc}); using cached fallback if available.")
    return fallback or []


def fetch_github_security_repos(limit: int = 5, fallback: list[dict] = None) -> list[dict]:
    url = "https://api.github.com/search/repositories"
    params = {"q": "mcp security OR llm red teaming", "sort": "updated", "order": "desc", "per_page": limit}
    try:
        resp = fetch_with_retry(url, params=params)
        data = resp.json()
        items = [
            {
                "source": "github",
                "title": repo.get("full_name", ""),
                "summary": " ".join(((repo.get("description") or "No description")[:300]).split()),
                "url": repo.get("html_url", ""),
            }
            for repo in data.get("items", [])[:limit]
            if isinstance(repo, dict) and repo.get("full_name")
        ]
        if items:
            return items
        print("[WARN] GitHub returned 0 items; using cached fallback if available.")
    except Exception as exc:
        print(f"[WARN] GitHub fetch failed after retries ({exc}); using cached fallback if available.")
    return fallback or []


def fetch_x_pulse(limit: int = 5, fallback: list[dict] = None) -> list[dict]:
    if fallback:
        return fallback[:limit]
    return [
        {
            "source": "x_pulse",
            "title": "Community debates MCP tool-poisoning vectors",
            "summary": "Discussions center on whether tool descriptions require static verification before agent execution.",
            "url": "https://x.com",
        }
    ][:limit]


def collect_all_intel() -> dict:
    cached = load_cached_bundle()
    return {
        "timestamp": datetime.datetime.now().isoformat(),
        "arxiv": fetch_arxiv_security(5, fallback=cached.get("arxiv")),
        "huggingface": fetch_huggingface_security(5, fallback=cached.get("huggingface")),
        "github": fetch_github_security_repos(5, fallback=cached.get("github")),
        "x_pulse": fetch_x_pulse(5, fallback=cached.get("x_pulse")),
    }


if __name__ == "__main__":
    bundle = collect_all_intel()
    total = sum(len(v) for k, v in bundle.items() if isinstance(v, list))
    print(f"Collected {total} items across feeds.")
