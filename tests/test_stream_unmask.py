import importlib.util
import random
import unittest
from pathlib import Path

# name_masking has no package imports, so load it by path (the package __init__ needs a database).
_PATH = Path(__file__).resolve().parents[1] / "agents" / "FSAgent" / "access_control" / "name_masking.py"
_SPEC = importlib.util.spec_from_file_location("name_masking", _PATH)
name_masking = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(name_masking)

NAMES = {
    "BlockThrough": "MarbleSummit",
    "Blockthrough": "MarbleSummit_8e76",  # a spelling of the same client: client alias + hash
    "Samsung India": "OasisHollow",
    "Samsung USA": "JollyWeasel",
    "Samsung": "Shared_90e0",
}


def stream(masker, chunks):
    unmasker = name_masking.StreamUnmasker(masker)
    return [unmasker.feed(chunk) for chunk in chunks]


class StreamUnmaskTest(unittest.TestCase):
    def setUp(self):
        self.masker = name_masking.NameMasker(NAMES)

    def test_alias_split_across_chunks_is_restored(self):
        # chunks as the model streamed them on Dec 4 ('rough | MarbleS' then 'ummit | 2026-05')
        out = "".join(stream(self.masker, ["---|\n| Blockth", "rough | MarbleS", "ummit | 2026-05"]))
        self.assertEqual(out, "---|\n| Blockthrough | BlockThrough | 2026-05")

    def test_hash_suffix_is_not_left_behind(self):
        # 'MarbleSummit' alone is also an alias; it must wait to see whether '_8e76' follows
        out = "".join(stream(self.masker, ["MarbleSummit", "_8e76 resolves to **MarbleSummit**"]))
        self.assertEqual(out, "Blockthrough resolves to **BlockThrough**")
        self.assertNotIn("_8e76", out)

    def test_whole_alias_ending_a_chunk_waits_then_resolves_to_the_short_alias(self):
        out = "".join(stream(self.masker, ["| MarbleSummit", " | Apr-26"]))
        self.assertEqual(out, "| BlockThrough | Apr-26")

    def test_held_text_that_is_not_an_alias_is_released(self):
        out = "".join(stream(self.masker, ["Revenue in Mar", "ch was up"]))
        self.assertEqual(out, "Revenue in March was up")

    def test_plain_text_passes_straight_through(self):
        self.assertEqual(stream(self.masker, ["hello ", "world"]), ["hello ", "world"])

    def test_every_split_position_of_every_alias(self):
        for alias, name in ((a, n) for n, a in NAMES.items()):
            text = f"x {alias} y"
            for cut in range(1, len(text)):
                out = "".join(stream(self.masker, [text[:cut], text[cut:], " "]))
                self.assertEqual(out.rstrip(" "), self.masker.unmask(text), f"{alias!r} cut at {cut}")

    def test_random_chunking_matches_unmasking_the_whole_text(self):
        rng = random.Random(11)
        words = list(NAMES.values()) + ["revenue", "|", "Apr-26", "$2,480", "\n", "of", "Mar", "Marble"]
        for _ in range(3000):
            text = rng.choice([" ", "", "|"]).join(rng.choice(words) for _ in range(rng.randint(1, 12)))
            cuts = sorted(rng.sample(range(1, len(text)), min(len(text) - 1, rng.randint(0, 6)))) if len(text) > 1 else []
            pieces = [text[a:b] for a, b in zip([0] + cuts, cuts + [len(text)])]
            streamed = "".join(stream(self.masker, pieces + [" "]))  # trailing chunk flushes any held tail
            self.assertEqual(streamed.rstrip(" "), self.masker.unmask(text).rstrip(" "), f"{pieces!r}")

    def test_alias_whose_ending_starts_another_alias_is_not_cut(self):
        # seen on prod: GeyserMeteor arrived as 'G' + 'eyserMeteor'; its ending 'Meteor' also starts
        # the alias MeteorOrbit, and the tail was held there, so 'Geyser' leaked out on its own
        masker = name_masking.NameMasker({"Freestar": "GeyserMeteor", "The Kite Factory": "MeteorOrbit"})
        out = "".join(stream(masker, ["| Forbes |\n| ", "G", "eyserMeteor", " |\n\nA few notes"]))
        self.assertEqual(out, "| Forbes |\n| Freestar |\n\nA few notes")
        # the other alias still resolves when it really is split
        out = "".join(stream(masker, ["| Meteor", "Orbit | x"]))
        self.assertEqual(out, "| The Kite Factory | x")

    def test_random_chunking_with_heavily_overlapping_aliases(self):
        rng = random.Random(5)
        words = ["Geyser", "Meteor", "Orbit", "Lantern", "Cinder", "Odyssey", "Pixel", "Zenith", "Proton", "Copper"]
        for trial in range(300):
            aliases = set()
            while len(aliases) < 12:  # compound aliases whose halves recur as the start of other aliases
                aliases.add("".join(rng.sample(words, rng.choice([1, 2, 2, 3]))))
            names = {f"Client {i}": a for i, a in enumerate(sorted(aliases))}
            masker = name_masking.NameMasker(names)
            for _ in range(40):
                pool = list(aliases) + ["x", " | ", "\n", "Meteor", "Geyser", "G"]
                text = "".join(rng.choice(pool) for _ in range(rng.randint(1, 10)))
                cuts = sorted(rng.sample(range(1, len(text)), min(len(text) - 1, rng.randint(0, 6)))) if len(text) > 1 else []
                pieces = [text[a:b] for a, b in zip([0] + cuts, cuts + [len(text)])]
                streamed = "".join(stream(masker, pieces + [" "]))
                self.assertEqual(streamed.rstrip(" "), masker.unmask(text).rstrip(" "), f"{sorted(aliases)} {pieces!r}")

    def test_final_chunk_tail_is_held_back_not_emitted_half_unmasked(self):
        # the final non-partial response carries the full text, so a held tail is never shown wrong
        self.assertEqual(stream(self.masker, ["done MarbleS"]), ["done "])

    def test_no_aliases_means_nothing_is_held(self):
        masker = name_masking.NameMasker({})
        self.assertEqual(stream(masker, ["a", "b"]), ["a", "b"])


if __name__ == "__main__":
    unittest.main()
