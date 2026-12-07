"""OpenAlex client (CC0 data, no key required for light use).

An optional free API key (env OPENALEX_API_KEY) raises rate limits.
Identifiers accepted: arXiv id (1706.03762 / arXiv:1706.03762),
DOI (10.xxxx/... or doi:10.xxxx/...), OpenAlex work id (W2626778328).
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.openalex.org"
WORK_FIELDS = (
    "id,title,display_name,publication_year,authorships,"
    "cited_by_count,primary_topic,doi,referenced_works"
)
REF_FIELDS = (
    "id,title,display_name,publication_year,authorships,"
    "cited_by_count,primary_topic,doi"
)


class OpenAlexError(RuntimeError):
    pass


def resolve_identifier(identifier: str) -> str:
    """Return the OpenAlex /works/<id> path segment for an identifier."""
    ident = identifier.strip()
    arxiv = re.fullmatch(r"(?:arxiv:)?(\d{4}\.\d{4,5})(?:v\d+)?", ident, re.I)
    if arxiv:
        return f"doi:10.48550/arXiv.{arxiv.group(1)}"
    if re.fullmatch(r"W\d+", ident):
        return ident
    if ident.lower().startswith("doi:"):
        return "doi:" + ident[4:]
    if re.fullmatch(r"10\.\d{4,9}/\S+", ident):
        return "doi:" + ident
    if ident.startswith("https://openalex.org/"):
        return ident.rsplit("/", 1)[-1]
    raise OpenAlexError(
        f"Unrecognized identifier {identifier!r}; pass an arXiv id, DOI, or OpenAlex W-id."
    )


def _get(path: str, params: dict) -> dict:
    query = dict(params)
    api_key = os.environ.get("OPENALEX_API_KEY")
    if api_key:
        query["api_key"] = api_key
    mailto = os.environ.get("OPENALEX_MAILTO")
    if mailto:
        query["mailto"] = mailto
    url = f"{API}{path}?{urllib.parse.urlencode(query)}"
    request = urllib.request.Request(
        url, headers={"User-Agent": "paper-ancestry/1.0 (clean-room CLI)"}
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        if err.code == 429:
            raise OpenAlexError(
                "OpenAlex rate limit hit (HTTP 429). Wait a bit, or set a free "
                "OPENALEX_API_KEY (https://help.openalex.org/api/authentication/)."
            ) from err
        if err.code == 404:
            raise OpenAlexError(f"OpenAlex has no record for {path} (HTTP 404).") from err
        raise OpenAlexError(f"OpenAlex HTTP {err.code} for {path}.") from err
    except urllib.error.URLError as err:
        raise OpenAlexError(f"Network error reaching OpenAlex: {err.reason}") from err


def fetch_paper_and_references(identifier: str) -> tuple[dict, list[dict]]:
    work_id = resolve_identifier(identifier)
    paper = _get(f"/works/{urllib.parse.quote(work_id, safe=':./')}", {"select": WORK_FIELDS})
    ref_ids = [url.rsplit("/", 1)[-1] for url in paper.get("referenced_works") or []]
    references: list[dict] = []
    for start in range(0, len(ref_ids), 50):
        batch = ref_ids[start : start + 50]
        data = _get(
            "/works",
            {
                "filter": "openalex_id:" + "|".join(batch),
                "per-page": "50",
                "select": REF_FIELDS,
            },
        )
        references.extend(data.get("results") or [])
    return paper, references
