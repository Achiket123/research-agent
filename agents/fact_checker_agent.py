from clients import vector_store


def _check_list(claims):
    supported = []
    notes = []
    for claim in claims:
        evidence = vector_store.find_supporting_evidence(claim)
        if evidence:
            supported.append(claim)
            src = evidence[0][0] if evidence and evidence[0] else "scraped content"
            notes.append(f"Verified claim against evidence ({src}): {claim}")
        else:
            # No stored evidence cleared the similarity threshold, so the
            # claim is dropped rather than kept - an unsupported claim in
            # a market-gap or recommendation is exactly the failure mode
            # fact-checking exists to catch. The removal is still logged
            # so it's auditable rather than silently disappearing.
            notes.append(f"Removed unsupported claim (no matching evidence above threshold): {claim}")
    return supported, notes


def fact_check(analysis):
    """
    Verifies market_gaps and recommendations against scraped evidence in vector store,
    returning verification notes for transparency in the report.
    """
    all_notes = []

    checked_gaps, gap_notes = _check_list(analysis.get("market_gaps", []))
    analysis["market_gaps"] = checked_gaps
    all_notes.extend(gap_notes)

    checked_recs, rec_notes = _check_list(analysis.get("recommendations", []))
    analysis["recommendations"] = checked_recs
    all_notes.extend(rec_notes)

    return analysis, all_notes