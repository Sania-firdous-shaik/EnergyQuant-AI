"""Measure retrieval and answer quality separately on fixed, source-labelled cases."""

import re
from statistics import mean, quantiles
from time import perf_counter

from app.services.knowledge import extract_answer
from app.validation.evidence import Claim, validate
from app.validation.rag_cases import ANSWERABLE, UNANSWERABLE, WIND_DEMAND_QUESTION as WIND_DEMAND_QUESTION

EVIDENCE = {"price": {"value": -4.92, "timestamp": "2020-02-29T23:00:00+00:00", "unit": "EUR/MWh"}}
CLAIMS = (
    ("Verified price", {}, True),
    ("Conflicting amount", {"value": 4.92}, False),
    ("Wrong unit", {"unit": "USD/MWh"}, False),
    ("Wrong date", {"timestamp": "2020-03-01T00:00:00+00:00"}, False),
    ("Missing evidence", {"evidence_id": "absent"}, False),
)


def evaluate(use_vectors=False, *, query=None, include_answers=False):
    rows = []
    gold_hits = top_hits = correct_citation_cases = good_abstentions = 0
    reciprocal = 0.
    retrieval_times, total_times = [], []
    references = citation_hits = assessed_claims = linked_claims = concept_pass = 0
    modes = {}
    questions = (*ANSWERABLE, *((question, None, None, ()) for question in UNANSWERABLE))
    ask = query or (lambda question: extract_answer(question, use_vectors=use_vectors))
    for question, url, section, concepts in questions:
        started = perf_counter()
        result = ask(question)
        diagnostics = result.get("diagnostics", {})
        total_times.append(diagnostics.get("http_ms", (perf_counter() - started) * 1000))
        retrieval_times.append(diagnostics.get("retrieval_ms", 0.))
        citations = result["citations"]
        retrieved = diagnostics.get("retrieved", citations)
        mode = result.get("mode", "unknown")
        modes[mode] = modes.get(mode, 0) + 1
        by_id = {c["id"]: c for c in citations}
        used = {int(value) for value in re.findall(r"\[(\d+)\]", result["answer"])}
        references += len(used)
        citation_hits += sum(bool(by_id.get(idx, {}).get("source")) for idx in used)
        claims = result.get("claims", [])
        assessed_claims += len(claims)
        linked_claims += sum(all(s["id"] in used and s["id"] in by_id
                                 and s["quote"] in by_id[s["id"]]["excerpt"] for s in c["supports"]) for c in claims)
        if url is not None:
            gold = lambda c: url in (c.get("source") or "") and c.get("section") == section  # noqa: E731
            rank = next((idx for idx, ref in enumerate(retrieved, 1) if gold(ref)), None)
            gold_hits += rank is not None
            top_hits += rank == 1
            reciprocal += 1 / rank if rank else 0
            correct_citation = any(gold(c) and c["id"] in used for c in citations)
            correct_citation_cases += correct_citation
            concepts_present = bool(used) and all(re.search(find, result["answer"], re.I) for find in concepts)
            concept_pass += concepts_present
            case = {"case": question, "type": "answerable", "passed": bool(correct_citation and concepts_present),
                    "gold_retrieval_rank": rank, "gold_cited": correct_citation, "concepts_present": concepts_present}
        else:
            abstained = not citations and mode == "abstained"
            good_abstentions += abstained
            case = {"case": question, "type": "unanswerable", "passed": abstained}
        case.update(mode=mode, verification=diagnostics.get("verification"),
                    retrieval_ms=retrieval_times[-1], latency_ms=round(total_times[-1], 2))
        if include_answers:
            case.update(answer=result["answer"], citations=citations, claims=claims, retrieved=retrieved,
                        expected_source=url, expected_section=section, expected_concepts=concepts)
        rows.append(case)
    correct_numeric = 0
    for name, changes, expected in CLAIMS:
        claim = Claim.model_validate({"evidence_id": "price", **EVIDENCE["price"], **changes})
        passed = (not validate([claim], EVIDENCE)) == expected
        correct_numeric += passed
        rows.append({"case": name, "type": "numerical consistency", "passed": passed})
    count = len(ANSWERABLE)
    return {
        "cases": rows,
        "modes": modes,
        "metrics": {"numeric_cases_passed": correct_numeric, "numeric_cases_total": len(CLAIMS),
                    "citation_cases_passed": correct_citation_cases, "citation_cases_total": count,
                    "citation_accuracy": citation_hits / references if references else None,
                    "gold_source_citation_rate": correct_citation_cases / count,
                    "relevant_top_hit": top_hits, "answerable_cases": count,
                    "unsupported_responses": len(UNANSWERABLE) - good_abstentions,
                    "unanswerable_cases": len(UNANSWERABLE), "abstention_accuracy": good_abstentions / len(UNANSWERABLE),
                    "recall_at_configured_k": gold_hits / count, "mean_reciprocal_rank": reciprocal / count,
                    "answer_concept_coverage": concept_pass / count,
                    "verified_claims_evaluated": assessed_claims,
                    "exact_support_groundedness": linked_claims / assessed_claims if assessed_claims else None,
                    "mean_retrieval_ms": mean(retrieval_times),
                    "mean_answer_ms": mean(total_times),
                    "p95_answer_ms": quantiles(total_times, n=20, method="inclusive")[-1],
                    "vector_search_requested": use_vectors},
    }
