PATHOGENIC = {"pathogenic", "likely pathogenic", "pathogenic/likely pathogenic"}
BENIGN = {"benign", "likely benign", "benign/likely benign"}
METHOD = "clinvar-germline-v1"


def review_status(variant):
    evidence = variant["evidence"]
    if not evidence:
        return "uncertain", "A confirmed ClinVar reference is needed."
    if not evidence["single_allele"]:
        return "uncertain", "This record needs manual review of the allele or variant set."
    if evidence["review_stars"] < 2:
        return "uncertain", "ClinVar evidence is limited, conflicting, or lacks germline review."
    classification = evidence["classification"].casefold()
    if classification in PATHOGENIC:
        return "finding", "ClinVar reports a pathogenic or likely pathogenic germline classification."
    if classification in BENIGN:
        return "benign", "ClinVar reports a benign or likely benign germline classification."
    return "uncertain", "The germline classification is uncertain or outside this review method."


def review_variants(variants):
    findings = []
    for row in sorted(variants, key=lambda variant: variant.id):
        variant = row.to_dict()
        status, reason = review_status(variant)
        findings.append({**variant, "status": status, "reason": reason})

    counts = {key: sum(item["status"] == key for item in findings) for key in ("finding", "uncertain", "benign")}
    status = "finding" if counts["finding"] else "uncertain" if counts["uncertain"] else "benign"
    return {"method": METHOD, "status": status, "counts": counts, "findings": findings}
