# ============================================================
# SPELL CORRECTOR (CATALOG DICTIONARY, DETERMINISTIC)
# ============================================================

from typing import Set, List
import re


# ------------------------------------------------------------
# TOKENIZE
# ------------------------------------------------------------

def _tokenize(text: str) -> List[str]:

    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)

    return [t for t in text.split() if t]


# ------------------------------------------------------------
# BUILD DICTIONARY FROM CATALOG
# ------------------------------------------------------------

def build_dictionary(items) -> Set[str]:

    words = set()

    for i in items:

        if isinstance(i, dict):

            item_name = i.get("item_name") or ""

            brand = i.get("brand")

            category = i.get("category")

        else:

            item_name = i.item_name

            brand = i.metadata.get("brand")

            category = i.metadata.get("category")

        words.update(_tokenize(item_name))

        if brand:
            words.update(_tokenize(brand))

        if category:
            words.update(_tokenize(category))

    return words



def build_dictionary_index(dictionary):

    index = {}

    for word in dictionary:

        if not word:
            continue

        first = word[0]

        if first not in index:
            index[first] = []

        index[first].append(word)

    return index
# ------------------------------------------------------------
# EDIT DISTANCE (LEVENSHTEIN)
# ------------------------------------------------------------

def _edit_distance(a: str, b: str) -> int:

    if a == b:
        return 0

    if not a:
        return len(b)

    if not b:
        return len(a)

    prev = list(range(len(b) + 1))

    for i, ca in enumerate(a, 1):

        curr = [i]

        for j, cb in enumerate(b, 1):

            insert_cost = curr[j - 1] + 1
            delete_cost = prev[j] + 1
            replace_cost = prev[j - 1] + (ca != cb)

            curr.append(min(insert_cost, delete_cost, replace_cost))

        prev = curr

    return prev[-1]


# ------------------------------------------------------------
# CORRECT QUERY
# ------------------------------------------------------------

def correct_query(
    text: str,
    dictionary: Set[str],
    dictionary_index=None,
    *,
    max_distance: int = 2,
) -> str:

    tokens = _tokenize(text)
    corrected = []

    for t in tokens:

        if t.isdigit():
            corrected.append(t)
            continue

        if t in dictionary:
            corrected.append(t)
            continue

        best_word = None
        best_dist = max_distance + 1

        candidate_words = dictionary

        if dictionary_index and t:
            candidate_words = dictionary_index.get(
                t[0],
                [],
            )

        for w in candidate_words:

            d = _edit_distance(t, w)

            if d < best_dist:
                best_dist = d
                best_word = w

                if d == 1:
                    break

        # Only allow correction when confidence is high
        # Prevent rewriting real words like "chair" → "hair"
        if (
            best_word
            and best_dist == 1
            and len(t) >= 5
            and t[0] == best_word[0]  # same first letter
        ):
            corrected.append(best_word)
        else:
            corrected.append(t)

    return " ".join(corrected)