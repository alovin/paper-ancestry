"""Scoring, branching, blame and stakes for a paper's references.

Every number is a transparent rule, no model guessing:

  score(reference) = 1 + min(5, log10(1 + cited_by_count))

so an uncited reference still counts 1, and a 100k-citation landmark
counts about 6. Branches group references by their primary topic (OpenAlex);
references without a topic fall into "Unclassified". A branch's *stake*
is its share of the total score. *Blame* splits each reference's score
equally among its authors and ranks the people behind the paper.
*Merges* are authors who appear in more than one branch — the places
where idea branches actually touch.
"""

from __future__ import annotations

import math
from collections import defaultdict


def reference_score(cited_by_count: int | None) -> float:
    citations = max(0, cited_by_count or 0)
    return 1.0 + min(5.0, math.log10(1 + citations))


def normalize_work(raw: dict) -> dict:
    """Reduce an OpenAlex work (or fixture record) to what we need."""
    authors = []
    for authorship in raw.get("authorships") or []:
        author = authorship.get("author") or {}
        name = author.get("display_name") or authorship.get("display_name")
        if name:
            authors.append(name)
    if not authors and raw.get("authors"):
        authors = list(raw["authors"])
    topic = None
    primary = raw.get("primary_topic") or {}
    if isinstance(primary, dict):
        topic = primary.get("display_name")
    topic = topic or raw.get("topic") or "Unclassified"
    return {
        "id": raw.get("id"),
        "title": raw.get("title") or raw.get("display_name") or "(untitled)",
        "year": raw.get("publication_year") or raw.get("year"),
        "authors": authors,
        "cited_by_count": raw.get("cited_by_count") or 0,
        "topic": topic,
        "doi": raw.get("doi"),
    }


def analyze(paper: dict, references: list[dict]) -> dict:
    """Build branches, stakes, blame and merges from normalized records."""
    refs = []
    for ref in references:
        entry = dict(ref)
        entry["score"] = round(reference_score(ref.get("cited_by_count")), 4)
        refs.append(entry)
    refs.sort(key=lambda r: (-r["score"], r["year"] or 9999, r["title"]))

    total = sum(r["score"] for r in refs)
    branch_map: dict[str, list[dict]] = defaultdict(list)
    for ref in refs:
        branch_map[ref["topic"]].append(ref)

    branches = []
    for topic, members in branch_map.items():
        score = sum(m["score"] for m in members)
        years = [m["year"] for m in members if m["year"]]
        branches.append(
            {
                "topic": topic,
                "score": round(score, 4),
                "stake": round(score / total, 4) if total else 0.0,
                "count": len(members),
                "earliest_year": min(years) if years else None,
                "latest_year": max(years) if years else None,
                "references": members,
            }
        )
    branches.sort(key=lambda b: (-b["score"], b["topic"]))

    blame_scores: dict[str, float] = defaultdict(float)
    author_branches: dict[str, set[str]] = defaultdict(set)
    author_papers: dict[str, int] = defaultdict(int)
    for ref in refs:
        if not ref["authors"]:
            continue
        share = ref["score"] / len(ref["authors"])
        for name in ref["authors"]:
            blame_scores[name] += share
            author_branches[name].add(ref["topic"])
            author_papers[name] += 1
    blame = [
        {
            "author": name,
            "score": round(score, 4),
            "share": round(score / total, 4) if total else 0.0,
            "papers": author_papers[name],
            "branches": sorted(author_branches[name]),
        }
        for name, score in sorted(blame_scores.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    merges = [b for b in blame if len(b["branches"]) > 1]

    concentration = round(sum(b["stake"] ** 2 for b in branches), 4)  # HHI
    return {
        "paper": paper,
        "reference_count": len(refs),
        "total_score": round(total, 4),
        "branches": branches,
        "blame": blame,
        "merges": merges,
        "branch_concentration_hhi": concentration,
    }


def render_text(result: dict, top_refs_per_branch: int = 5, top_blame: int = 10) -> str:
    paper = result["paper"]
    lines = []
    title = paper["title"]
    year = f" ({paper['year']})" if paper.get("year") else ""
    lines.append(f"{title}{year}")
    if paper.get("authors"):
        lines.append("  by " + ", ".join(paper["authors"][:6]))
    lines.append(
        f"  {result['reference_count']} references · "
        f"{len(result['branches'])} branches · "
        f"concentration HHI {result['branch_concentration_hhi']}"
    )
    lines.append("")
    for branch in result["branches"]:
        span = ""
        if branch["earliest_year"]:
            span = f" · {branch['earliest_year']}–{branch['latest_year']}"
        lines.append(
            f"* {branch['topic']}  stake {branch['stake']:.1%} "
            f"({branch['count']} refs{span})"
        )
        shown = branch["references"][:top_refs_per_branch]
        for i, ref in enumerate(shown):
            last = i == len(shown) - 1 and branch["count"] <= top_refs_per_branch
            elbow = "└─" if last else "├─"
            ref_year = ref["year"] or "????"
            first_author = ref["authors"][0] if ref["authors"] else "?"
            lines.append(
                f"|  {elbow} [{ref_year}] {ref['title']} "
                f"— {first_author} et al. (score {ref['score']:.2f})"
            )
        hidden = branch["count"] - len(shown)
        if hidden > 0:
            lines.append(f"|  └─ … {hidden} more")
    lines.append("")
    lines.append("blame (people behind the references):")
    for entry in result["blame"][:top_blame]:
        lines.append(
            f"  {entry['author']}: {entry['share']:.1%} "
            f"across {entry['papers']} reference(s)"
        )
    if result["merges"]:
        lines.append("")
        lines.append("merges (authors spanning multiple branches):")
        for entry in result["merges"][:top_blame]:
            lines.append(f"  {entry['author']}: {' × '.join(entry['branches'])}")
    return "\n".join(lines)
