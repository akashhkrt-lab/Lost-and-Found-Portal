"""Rule-based Lost/Found item matching for the Lost & Found Portal.

The matcher compares text fields only. It does not perform image recognition.
"""
from difflib import SequenceMatcher
import re


def _words(value):
    return set(re.findall(r"[a-z0-9]+", (value or "").casefold()))


def _name_similarity(first, second):
    first_text = " ".join((first or "").casefold().split())
    second_text = " ".join((second or "").casefold().split())
    if not first_text or not second_text:
        return 0.0
    sequence_score = SequenceMatcher(None, first_text, second_text).ratio()
    first_words, second_words = _words(first_text), _words(second_text)
    union = first_words | second_words
    token_score = len(first_words & second_words) / len(union) if union else 0.0
    # The better of character-order similarity and word overlap handles
    # both small spelling variations and reordered item names.
    return max(sequence_score, token_score)


def _field_similarity(first, second):
    first_words, second_words = _words(first), _words(second)
    if not first_words or not second_words:
        return 0.0
    union = first_words | second_words
    return len(first_words & second_words) / len(union)


def calculate_match(lost_item, found_item):
    """Return a transparent weighted score (0-100) and component scores."""
    name = _name_similarity(lost_item["item_name"], found_item["item_name"])
    category = _field_similarity(lost_item["category"], found_item["category"])
    location = _field_similarity(lost_item["location"], found_item["location"])
    description = _field_similarity(lost_item["description"], found_item["description"])

    score = (name * 60) + (category * 15) + (location * 15) + (description * 10)
    return {
        "score": round(score, 1),
        "name_score": round(name * 100, 1),
        "category_score": round(category * 100, 1),
        "location_score": round(location * 100, 1),
        "description_score": round(description * 100, 1),
    }


def find_matches(items, minimum_score=40.0, limit=100):
    """Find likely Lost/Found pairs from an iterable of database rows."""
    lost_items = [dict(item) for item in items if item["status"] == "Lost"]
    found_items = [dict(item) for item in items if item["status"] == "Found"]
    results = []

    for lost_item in lost_items:
        for found_item in found_items:
            components = calculate_match(lost_item, found_item)
            # A meaningful item-name similarity is required; other matching
            # fields must not create a match between unrelated item names.
            if components["name_score"] < 30 or components["score"] < minimum_score:
                continue
            results.append({
                "lost_item": lost_item,
                "found_item": found_item,
                **components,
            })

    results.sort(key=lambda match: (
        match["score"],
        match["found_item"].get("created_at") or "",
        match["lost_item"].get("created_at") or "",
    ), reverse=True)
    return results[:limit]
