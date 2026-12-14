import hashlib
import re

SHARED_BASE = "Shared"
MIN_DIGEST_LENGTH = 4
MAX_DIGEST_LENGTH = 40


def _spelling_alias(base, spelling, taken):
    digest = hashlib.sha1(spelling.encode("utf-8")).hexdigest()
    for length in range(MIN_DIGEST_LENGTH, MAX_DIGEST_LENGTH + 1):
        alias = f"{base}_{digest[:length]}"
        if alias not in taken:
            return alias
    raise ValueError(f"cannot build a unique alias for {spelling!r}")


def group_name_variants(pairs):
    grouped = {}
    for client, spelling in pairs:
        if spelling and spelling.strip():
            grouped.setdefault(spelling, set()).add(client)
    return grouped


def build_name_aliases(client_alias, name_variants):
    aliases = {name: alias for name, alias in client_alias.items() if alias}
    taken = set(aliases.values())
    for spelling in sorted(name_variants):
        if not spelling.strip() or spelling in aliases:
            continue
        owners = name_variants[spelling]
        base = client_alias.get(next(iter(owners))) if len(owners) == 1 else None
        alias = _spelling_alias(base or SHARED_BASE, spelling, taken)
        aliases[spelling] = alias
        taken.add(alias)
    return aliases


def _pattern(keys):
    ordered = sorted(keys, key=lambda key: (-len(key), key))
    if not ordered:
        return None
    return re.compile("|".join(re.escape(key) for key in ordered))


def _substitute(pattern, replacements, text):
    if pattern is None:
        return text
    return pattern.sub(lambda match: replacements[match.group(0)], text)


class NameMasker:
    def __init__(self, name_to_alias):
        self._alias_for = {name: alias for name, alias in name_to_alias.items() if name and alias}
        self._name_for = {alias: name for name, alias in self._alias_for.items()}
        self._mask_pattern = _pattern(self._alias_for)
        self._unmask_pattern = _pattern(self._name_for)
        # Every proper prefix of every alias, including a whole alias that is also the start of a
        # longer one (MarbleSummit vs MarbleSummit_8e76). Used to spot an alias cut by a stream chunk.
        self._alias_prefixes = {alias[:end] for alias in self._name_for for end in range(1, len(alias))}
        self._longest_alias = max(map(len, self._name_for), default=0)

    def mask(self, text):
        return _substitute(self._mask_pattern, self._alias_for, text)

    def unmask(self, text):
        return _substitute(self._unmask_pattern, self._name_for, text)

    def pending_alias_length(self, text):
        # The tail of text that might still become an alias once more text arrives. It may not start
        # inside an alias that is already complete: GeyserMeteor must not be cut at "Meteor" just
        # because MeteorOrbit is also an alias. It may start at the beginning of one that could extend.
        found = self._unmask_pattern.finditer(text) if self._unmask_pattern else ()
        spans = [match.span() for match in found]
        for start in range(max(0, len(text) - self._longest_alias + 1), len(text)):
            if text[start:] in self._alias_prefixes and not any(a < start < b for a, b in spans):
                return len(text) - start
        return 0


class StreamUnmasker:
    """Unmasks streamed chunks without letting a chunk boundary split an alias.

    The model streams text in small pieces and an alias can be cut between two of them, so
    unmasking each piece alone misses it. The tail of each piece that could still grow into an
    alias is held back and joined with the next piece before unmasking.
    """

    def __init__(self, masker):
        self._masker = masker
        self._held = ""

    def feed(self, chunk):
        text = self._held + chunk
        keep = len(text) - self._masker.pending_alias_length(text)
        self._held = text[keep:]
        return self._masker.unmask(text[:keep])
