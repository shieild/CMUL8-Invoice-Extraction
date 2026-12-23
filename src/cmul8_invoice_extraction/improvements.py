"""Development experiments. The only evidence used at prediction time is OCR."""
from itertools import groupby
import re

from .common import FEATURES, FIELDS, version_for
from .extract import DATE, IDENTIFIER, KEYS, MONEY, normalize, propose, rank, spans, union

UNITS = re.compile(r"(?:kgs?|kilograms?|lbs?|pounds?|tonnes?)", re.I)
WEIGHT_LABEL = re.compile(r"(?:wt|weight|wgt)", re.I)
NEAR_KEYS = {
    **KEYS,
    "invoice_number": r"\b(?:invoice|inv)\.?\s*(?:number|no\b\.?|#|num)?",
    "invoice_date": r"\b(?:invoice\s+)?date\b",
    "purchase_order": r"\b(?:purchase\s+order|p[./ ]*\s*[o0]\b\.?|order\s+(?:no|number))",
    "amount_due": r"\b(?:(?:total|amount|amt)[.:\s]+(?:payment\s+)?due|balance(?:\s+due)?)\b",
    "total_amount": r"\b(?:grand\s+total|invoice\s+total|total\s+(?:invoice|amount)|total)\b(?![.:\s]+(?:payment\s+)?due)",
}


REFINED_KEYS = {
    **NEAR_KEYS,
    "invoice_number": (r"(?:\w{0,2}nvo[i1]ce[.:\s]+(?:number|no\b|#|num)\b|"
                       + NEAR_KEYS["invoice_number"] + ")"),
    "total_amount": (r"\binv[o0e]ice[\s.:]+total\b|" + NEAR_KEYS["total_amount"]),
}


def is_weight(words, i, refine=False):
    """A unit must qualify this number. Don't reject a whole invoice or row."""
    def neighbor(offset):
        j = i + offset
        if 0 <= j < len(words) and words[j]["line"] == words[i]["line"]:
            return words[j]["text"].strip(" .,:;()[]")
        return ""

    if refine:
        # The unit can be corrupt even when the "gross wt" label survives.
        prefix = " ".join(neighbor(o) for o in range(-4, 0))
        if re.search(r"\b(?:gross|net)\s+w(?:[a-z]{1,3}|eight)\b", prefix, re.I):
            return True
    return bool(UNITS.fullmatch(neighbor(1)) or UNITS.fullmatch(neighbor(-1))
                or WEIGHT_LABEL.fullmatch(neighbor(-1)))


def padded(box, width, height):
    """Leave some space around tight glyph boxes, scaling with text height."""
    x, y, right, bottom = box
    pad = max(1, round((bottom-y) * 0.20))
    return [max(0, x-pad), max(0, y-pad), min(width, right+pad), min(height, bottom+pad)]


def make_proposal(page, field, span, keyword, rule, distance):
    start, end, raw = span
    doc, number = page["id"], page["page"]
    return {
        "id": doc, "page": number, "field": field, "keyword": keyword,
        "proposal_id": f"{doc}-p{number}-{field}-{start}-{end}",
        "word_span": [start, end], "box": union(page["words"][start:end]),
        "width": page["width"], "height": page["height"],
        "raw": raw, "value": normalize(field, raw), "rule": rule,
        "distance": round(distance, 6), "selected": False,
    }


def candidates(words, refine=False):
    """Use contiguous OCR spans only. Accept punctuation at token boundaries."""
    for _, group in groupby(enumerate(words), key=lambda item: item[1]["line"]):
        line = list(group)
        for i, word in line:
            token = word["text"].strip(' |:;_#(){}[]<>"*,')
            if refine and i < line[-1][0]:
                next_token = words[i+1]["text"].strip(" |:;_")
                gap = words[i+1]["box"][0] - word["box"][2]
                # Combine only a decimal break, never two complete numbers.
                if (0 <= gap <= 2*(word["box"][3]-word["box"][1])
                        and (token.endswith(".") or next_token.startswith("."))
                        and MONEY.fullmatch(token+next_token)):
                    yield "amount", (i, i+2, token+next_token)
            if MONEY.fullmatch(token):
                yield "amount", (i, i+1, token)
            if IDENTIFIER.fullmatch(token) and not DATE.fullmatch(token):
                yield "id", (i, i+1, token)
            if DATE.fullmatch(token):
                yield "date", (i, i+1, token)
            if i+2 <= line[-1][0]:
                phrase = " ".join(w["text"] for w in words[i:i+3]).strip(" |:;_()[]")
                if DATE.fullmatch(phrase):
                    yield "date", (i, i+3, phrase)


def kind(field):
    if field in ("total_amount", "amount_due"):
        return "amount"
    return "date" if field == "invoice_date" else "id"


def nearby(page, refine=False):
    """Use positions even when Tesseract assigns a key and answer different lines."""
    words = page["words"]
    keys, _, postal = spans(words, exclude_po_box=True, patterns=REFINED_KEYS if refine else NEAR_KEYS)
    w, h = page["width"], page["height"]
    for category, span in candidates(words, refine):
        i, end, raw = span
        x, y, x2, y2 = union(words[i:end])
        for field, anchors in keys.items():
            if kind(field) != category or (field == "purchase_order" and i in postal):
                continue
            if refine and category == "amount":
                if end < len(words) and words[end]["text"].startswith("%") and words[end]["line"] == words[i]["line"]:
                    continue
                if raw.startswith(".") and i and words[i-1]["text"].isdigit():
                    continue
            for a, b, keyword in anchors:
                if (field == "purchase_order" and a in postal) or (i < b and end > a):
                    continue
                left, top, right, bottom = union(words[a:b])
                dy = abs((y+y2-top-bottom)/2)
                dx = max(left-x2, x-right, 0)
                if x >= right-0.005*w and dy <= 0.7*max(bottom-top, y2-y) and dx <= 0.48*w:
                    cost = (dx+2*dy)/w
                elif 0 <= y-bottom <= 0.05*h and dx <= 0.045*w:
                    cost = 0.15 + (y-bottom)/h + 2*dx/w
                else:
                    continue
                # A concrete label beats a bare heading such as "Invoice".
                if keyword.strip().lower().rstrip(".") in ("invoice", "inv", "date", "total"):
                    cost += 0.25
                if refine and field == "total_amount" and "total" in keyword.lower():
                    context = " ".join(t["text"] for t in words[max(0, i-3):i])
                    if re.search(r"\b(?:dollars|usd)\b", context, re.I):
                        cost = max(0, cost - 0.4)
                yield make_proposal(page, field, span, keyword, "nearby", cost)


def on_first_page(first, proposals, features):
    """Look for an exact, grounded repeat of the winning later-page value."""
    matches = []
    _, _, postal = spans(first["words"], exclude_po_box=True)
    for field in FIELDS:
        best = min((p for p in proposals if p["field"] == field), key=rank, default=None)
        if not best or best["page"] == 1:
            continue
        for category, span in candidates(first["words"], "refine" in features):
            if category != kind(field) or normalize(field, span[2]) != best["value"]:
                continue
            if field == "purchase_order" and span[0] in postal:
                continue
            if (field == "total_amount" and "weight" in features
                    and is_weight(first["words"], span[0], "refine" in features)):
                continue
            p = make_proposal(first, field, span, best["keyword"], "repeat", 0)
            p["source_proposal_id"] = best["proposal_id"]
            matches.append(p)
    return matches


def trial_proposals(pages, trial):
    features = FEATURES[trial]
    result = []
    for page in pages:
        if page.get("error"):
            continue
        original = propose(page, exclude_po_box=True)
        if "nearby" in features:
            # Keep baseline occurrences as lower-priority fallbacks.
            for p in original:
                p["distance"] += 1
            original.extend(nearby(page, "refine" in features))
        unique = {}
        for p in original:
            if ("weight" in features and p["field"] == "total_amount"
                    and is_weight(page["words"], p["word_span"][0], "refine" in features)):
                continue
            pid = p["proposal_id"]
            if pid not in unique or p["distance"] < unique[pid]["distance"]:
                unique[pid] = p
        result.extend(unique.values())
    if "page" in features and not pages[0].get("error"):
        result.extend(on_first_page(pages[0], result, features))
    for p in result:
        p["version"] = version_for(True, trial)
        if "boxes" in features:
            p["box"] = padded(p["box"], p["width"], p["height"])
    return result
