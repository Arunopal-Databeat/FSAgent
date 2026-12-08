import hashlib

FALLBACK_BASE = "Client"
MAX_ATTEMPTS = 64
MIN_DIGEST_LENGTH = 4
MAX_DIGEST_LENGTH = 40

ADJECTIVES = (
    "Amber", "Azure", "Bold", "Brave", "Bright", "Brisk", "Calm", "Clever", "Cobalt", "Copper",
    "Coral", "Crimson", "Cunning", "Curious", "Dapper", "Daring", "Dusky", "Eager", "Elegant",
    "Emerald", "Fierce", "Frosty", "Gentle", "Gilded", "Glad", "Golden", "Graceful", "Hardy",
    "Hazel", "Honest", "Hushed", "Indigo", "Ivory", "Jade", "Jolly", "Jovial", "Keen", "Kind",
    "Lively", "Lucky", "Lunar", "Magenta", "Maple", "Marble", "Merry", "Mighty", "Mint", "Misty",
    "Modest", "Mossy", "Nimble", "Noble", "Ochre", "Olive", "Onyx", "Opal", "Patient", "Pearl",
    "Placid", "Plucky", "Polar", "Proud", "Quartz", "Quick", "Quiet", "Radiant", "Rapid", "Regal",
    "Restless", "Rosy", "Ruby", "Rustic", "Sable", "Sage", "Sandy", "Scarlet", "Serene", "Shady",
    "Sharp", "Silent", "Silver", "Sleek", "Slate", "Smoky", "Snowy", "Solar", "Solid", "Steady",
    "Stellar", "Stormy", "Sturdy", "Sunny", "Swift", "Tawny", "Teal", "Tidal", "Timber",
    "Tranquil", "Trusty", "Umber", "Valiant", "Velvet", "Verdant", "Violet", "Vivid", "Warm",
    "Wary", "Wild", "Windy", "Wise", "Witty", "Zesty",
)

NOUNS = (
    "Albatross", "Anchor", "Badger", "Baker", "Bastion", "Beacon", "Bison", "Bobcat", "Bramble",
    "Breeze", "Brook", "Cairn", "Canyon", "Cedar", "Citadel", "Cobbler", "Comet", "Compass",
    "Condor", "Cove", "Coyote", "Crane", "Cricket", "Dolphin", "Drifter", "Dune", "Eagle",
    "Egret", "Ember", "Falcon", "Ferret", "Finch", "Fjord", "Forager", "Fox", "Gannet",
    "Gardener", "Gazelle", "Glacier", "Grove", "Harbor", "Hawk", "Heath", "Heron", "Hollow",
    "Hunter", "Ibis", "Jackal", "Keel", "Kestrel", "Kite", "Lantern", "Lark", "Lighthouse",
    "Lynx", "Marlin", "Mason", "Meadow", "Miller", "Mongoose", "Narwhal", "Nebula", "Ocelot",
    "Orchard", "Osprey", "Otter", "Owl", "Panther", "Pebble", "Pelican", "Pilot", "Pinnacle",
    "Plover", "Puma", "Quail", "Quill", "Rampart", "Ranger", "Raven", "Reef", "Ridge", "River",
    "Robin", "Sailor", "Salamander", "Scribe", "Sextant", "Shepherd", "Sparrow", "Spire",
    "Stallion", "Summit", "Swan", "Tanager", "Thicket", "Thrush", "Tinker", "Tiger", "Trapper",
    "Turret", "Valley", "Vault", "Viper", "Vintner", "Warden", "Weasel", "Weaver", "Wolf",
    "Wombat", "Wren", "Yak",
)


class AliasValidationError(ValueError):
    pass


def _candidates(name, adjectives, nouns):
    for attempt in range(MAX_ATTEMPTS):
        digest = hashlib.sha256(f"{name}\x00{attempt}".encode("utf-8")).digest()
        adjective = adjectives[int.from_bytes(digest[:4], "big") % len(adjectives)]
        noun = nouns[int.from_bytes(digest[4:8], "big") % len(nouns)]
        yield adjective + noun


def _fallback(name, unavailable):
    digest = hashlib.sha1(name.encode("utf-8")).hexdigest()
    for length in range(MIN_DIGEST_LENGTH, MAX_DIGEST_LENGTH + 1):
        alias = f"{FALLBACK_BASE}_{digest[:length]}"
        if alias.lower() not in unavailable:
            return alias
    raise ValueError(f"cannot build a fallback alias for {name!r}")


def assign_aliases(clients, seed_aliases, adjectives=ADJECTIVES, nouns=NOUNS):
    ordered = sorted(set(clients))
    real_names = {client.lower() for client in ordered}
    taken = set()
    aliases = {}

    for client in ordered:
        seeded = (seed_aliases.get(client) or "").strip()
        if seeded and seeded.lower() not in taken and seeded.lower() not in real_names:
            aliases[client] = seeded
            taken.add(seeded.lower())

    for client in ordered:
        if client in aliases:
            continue
        alias = next(
            (
                candidate
                for candidate in _candidates(client, adjectives, nouns)
                if candidate.lower() not in taken and candidate.lower() not in real_names
            ),
            None,
        )
        if alias is None:
            alias = _fallback(client, taken | real_names)
        aliases[client] = alias
        taken.add(alias.lower())

    return aliases


def validate_aliases(clients, aliases):
    real_names = {client.lower() for client in clients}
    owners = {}
    problems = []
    for client in sorted(set(clients)):
        alias = (aliases.get(client) or "").strip()
        if not alias:
            problems.append(f"{client!r} has no alias")
            continue
        if alias.lower() in real_names:
            problems.append(f"{client!r} has the alias {alias!r}, which is a real client name")
        if alias.lower() in owners:
            problems.append(f"{client!r} and {owners[alias.lower()]!r} share the alias {alias!r}")
        else:
            owners[alias.lower()] = client
    if problems:
        raise AliasValidationError("; ".join(problems))
