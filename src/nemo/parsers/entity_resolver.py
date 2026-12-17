"""Resolve explicit note mentions against the selected vault, not capitalization."""
from collections import defaultdict
import re

from nemo.search.search_engine import SearchEngine
from nemo.search.ranking import STOP

# Generic query words are not reliable short forms of a note title.
_COMMAND_WORDS = STOP | {
    "show", "find", "list", "connection", "connections", "connected",
    "relationship", "relationships", "related", "path", "paths", "explain",
    "describe", "compare", "contrast", "difference", "differences", "story",
}
_TOKEN = re.compile(r"\w+", re.UNICODE)


def _words(text):
    return tuple(_TOKEN.findall(str(text).casefold()))


class EntityResolver:
    def __init__(self, search_engine=None):
        self.search = search_engine or SearchEngine()
        self._exact = defaultdict(set)
        self._partial = defaultdict(set)
        for key, note in self.search.index.items():
            names = [note.get("title", key), *note.get("aliases", [])]
            path = note.get("path", key)
            names.extend([str(path), str(path).removesuffix(".md")])
            for name in names:
                words = _words(name)
                if words and (len(words) > 1 or words[0] not in _COMMAND_WORDS):
                    self._exact[words].add(key)
            # Preserve convenient first/last name matching, but never pick a
            # title fragment if multiple indexed notes share it.
            title = _words(note.get("title", key))
            for word in title:
                if len(word) > 1 and word not in _COMMAND_WORDS:
                    self._partial[(word,)].add(key)
        self._max_words = max(map(len, self._exact), default=1)

    def resolve(self, entity):
        return self.search.search_by_title(entity)

    def mentions(self, text):
        """Return ordered mention/candidate pairs, preferring longer exact names."""
        words = _words(text)
        found = []
        seen = set()
        position = 0
        while position < len(words):
            for length in range(min(self._max_words, len(words) - position), 0, -1):
                phrase = words[position:position + length]
                candidates = self._exact.get(phrase) or self._partial.get(phrase)
                if not candidates:
                    continue
                keys = tuple(sorted(candidates))
                if keys not in seen:
                    found.append((" ".join(phrase), keys))
                    seen.add(keys)
                position += length
                break
            else:
                position += 1
        return found
