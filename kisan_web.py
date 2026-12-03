"""Web search for Kisan Mitra, used only when our own knowledge base cannot answer.

1. Gemini with Google Search grounding.  2. Backup: Tavily (only if the secret TAVILY_API_KEY exists).
Only links from trusted farming / government / university sites are accepted and shown.
The farmer's question is sent to Google (and to Tavily if used).
"""
import html
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

import requests

TIMEOUT = 15
SITES = ("icar.org.in", "agritech.tnau.ac.in", "agriwelfare.gov.in", "krishi.maharashtra.gov.in", "vikaspedia.in")
# government, research and university addresses (KVKs and agricultural universities use these)
TRUSTED_ENDINGS = ("gov.in", "nic.in", "res.in", "ac.in", "edu.in", "edu", "icar.org.in", "vikaspedia.in", "fao.org")


def trusted(site):
    site = (site or "").lower().strip().removeprefix("www.")
    if any(site == e or site.endswith("." + e) for e in TRUSTED_ENDINGS):
        return True
    return bool(re.fullmatch(r"(kvk[\w-]*|[\w-]*kvk)\.(org|in|org\.in)", site))


def _page(source):
    """Follow the link once to get its real address and page title (keeps the old values if that fails)."""
    try:
        with requests.get(source["url"], timeout=4, stream=True, headers={"User-Agent": "Mozilla/5.0"}) as r:
            site = urlparse(r.url).netloc.removeprefix("www.")
            if not trusted(site):
                return source
            head = next(r.iter_content(60000), b"").decode(r.encoding or "utf-8", "replace")
            m = re.search(r"<title[^>]*>(.*?)</title>", head, re.I | re.S)
            title = " ".join(html.unescape(m.group(1)).split())[:90] if m and r.ok else ""
            return {"url": r.url, "site": site, "title": title or source["title"]}
    except requests.RequestException:
        return source


def gemini_search(client, model, prompt, system):
    """(answer, sources) using Google Search grounding. Raises on error; sources may be empty."""
    from google.genai import types
    r = client.models.generate_content(
        model=model, contents=prompt,
        config=types.GenerateContentConfig(system_instruction=system, temperature=0.2,
                                           tools=[types.Tool(google_search=types.GoogleSearch())]))
    meta = r.candidates[0].grounding_metadata if r.candidates else None
    sources, seen = [], set()
    for chunk in (getattr(meta, "grounding_chunks", None) or []):
        web = chunk.web
        if not web or not web.uri:
            continue
        # Google gives a redirect link; the site name is in "domain" or "title"
        site = (getattr(web, "domain", None) or web.title or "").removeprefix("www.")
        if trusted(site) and web.uri not in seen:
            seen.add(web.uri)
            sources.append({"url": web.uri, "site": site, "title": web.title or site})
    with ThreadPoolExecutor(4) as pool:
        sources = list(pool.map(_page, sources[:4]))
    return (r.text or "").strip(), sources


def tavily_search(api_key, query):
    """Up to 4 results from trusted sites: [{url, site, title, text}]."""
    r = requests.post("https://api.tavily.com/search", timeout=TIMEOUT,
                      headers={"Authorization": f"Bearer {api_key}"},
                      json={"query": query, "max_results": 4, "include_domains": [*SITES, "gov.in", "res.in", "ac.in"]})
    r.raise_for_status()
    out = []
    for x in r.json().get("results", []):
        site = urlparse(x.get("url", "")).netloc.removeprefix("www.")
        if trusted(site):
            out.append({"url": x["url"], "site": site, "title": (x.get("title") or site)[:90],
                        "text": (x.get("content") or "")[:1200]})
    return out
