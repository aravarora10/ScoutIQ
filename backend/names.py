"""Shared reference-name matching, independent of scouting criteria."""
import re
import unicodedata
from functools import lru_cache


@lru_cache(maxsize=8192)
def folded(name):
    decomposed = unicodedata.normalize('NFKD', name.casefold())
    return ' '.join(''.join(c for c in decomposed if not unicodedata.combining(c)).split())


def supplied_name(prompt, generated):
    """Keep the user's spelling and avoid accepting a model-expanded surname."""
    target = folded(generated)
    words = list(re.finditer(r"\w+(?:[’'.-]\w+)*", prompt))
    best = None
    for i, word in enumerate(words):
        for end in words[i:i + len(target.split())]:
            phrase = prompt[word.start():end.end()]
            key = folded(phrase)
            if key == target:
                return phrase
            if key not in target:
                break
            if len(key) >= 2 and (best is None or len(phrase) > len(best)):
                best = phrase
    return best


def matching_names(query, names):
    query = ' '.join(query.split())
    if not query:
        return []
    if query in names:
        return [query]
    same_casefold = [n for n in names if n.casefold() == query.casefold()]
    if same_casefold:
        return same_casefold
    key = folded(query)
    if not key:
        return []
    exact = [n for n in names if folded(n) == key]
    return exact or sorted(n for n in names if key in folded(n))
