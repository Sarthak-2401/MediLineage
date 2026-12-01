import re
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree

ENDPOINT = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
REVIEW_STARS = {
    "practice guideline": 4,
    "reviewed by expert panel": 3,
    "criteria provided, multiple submitters, no conflicts": 2,
}


class ClinVarUnavailable(Exception):
    pass


class VariantNotFound(Exception):
    pass


def node_text(node, path):
    return (node.findtext(path) or "").strip()


def condition_reviews(record):
    reviews = []
    for row in record.findall("./ClassifiedRecord/RCVList/RCVAccession")[:25]:
        conditions = [
            " ".join(condition.text.split()) for condition in row.findall(
                "./ClassifiedConditionList/ClassifiedCondition"
            ) if condition.text and condition.text.strip()
        ]
        if not conditions:
            continue
        germline = row.find("./RCVClassifications/GermlineClassification")
        accession = row.get("Accession", "")
        reviews.append({
            "conditions": conditions,
            "classifications": [description.text.strip() for description in germline.findall("Description")
                                if description.text and description.text.strip()] if germline is not None else [],
            "review_status": node_text(germline, "ReviewStatus") if germline is not None else "",
            "source_url": f"https://www.ncbi.nlm.nih.gov/clinvar/{accession}/"
                          if re.fullmatch(r"RCV[0-9]+", accession) else None,
        })
    return reviews


def parse_record(xml, variation_id):
    root = ElementTree.fromstring(xml)
    records = [root] if root.tag == "VariationArchive" else root.findall(".//VariationArchive")
    record = next((row for row in records if row.get("VariationID") == str(variation_id)), None)
    if record is None:
        if root.tag in {"ClinVarResult-Set", "ClinVarVariationRelease", "VariationArchive"}:
            raise VariantNotFound
        raise ClinVarUnavailable("ClinVar returned an unexpected response.")
    accession = record.get("Accession", "")
    version = record.get("Version", "")
    title = record.get("VariationName", "")
    if not re.fullmatch(r"VCV[0-9]+", accession) or not version.isdecimal() or not title:
        raise ClinVarUnavailable("ClinVar returned an incomplete record.")

    allele = record.find("./ClassifiedRecord/SimpleAllele")
    classification = record.find("./ClassifiedRecord/Classifications/GermlineClassification")
    genes = sorted({
        gene.get("Symbol") for gene in record.findall("./ClassifiedRecord/SimpleAllele/GeneList/Gene")
        if gene.get("Symbol")
    })
    review = node_text(classification, "ReviewStatus") if classification is not None else ""
    descriptions = classification.findall("Description") if classification is not None else []
    values = dict.fromkeys(description.text.strip() for description in descriptions
                           if description.text and description.text.strip())
    dates = [description.get("DateLastEvaluated") for description in descriptions
             if description.get("DateLastEvaluated")]
    return {
        "variation_id": variation_id,
        "accession": f"{accession}.{version}",
        "title": title,
        "genes": genes,
        "condition_reviews": condition_reviews(record),
        "classification": " / ".join(values),
        "review_status": review,
        "review_stars": REVIEW_STARS.get(review.casefold(), 0),
        "last_evaluated": max(dates, default=None)
        or (classification.get("DateLastEvaluated") if classification is not None else None),
        "single_allele": allele is not None,
        "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_url": f"https://www.ncbi.nlm.nih.gov/clinvar/variation/{variation_id}/",
    }


def fetch_record(variation_id):
    query = urlencode({
        "db": "clinvar", "id": variation_id, "rettype": "vcv",
        "is_variationid": "true", "retmode": "xml", "tool": "medilineage",
    })
    request = Request(f"{ENDPOINT}?{query}", headers={"Accept": "application/xml"})
    try:
        with urlopen(request, timeout=8) as response:
            xml = response.read(8_000_001)
        if len(xml) > 8_000_000:
            raise ClinVarUnavailable("This ClinVar record is too large to review in the app.")
        return parse_record(xml, variation_id)
    except HTTPError as error:
        if error.code == 404:
            raise VariantNotFound from error
        raise ClinVarUnavailable("ClinVar is temporarily unavailable. Try again shortly.") from error
    except (URLError, TimeoutError, ElementTree.ParseError) as error:
        raise ClinVarUnavailable("ClinVar is temporarily unavailable. Try again shortly.") from error
