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

    def mask(self, text):
        return _substitute(self._mask_pattern, self._alias_for, text)

    def unmask(self, text):
        return _substitute(self._unmask_pattern, self._name_for, text)
