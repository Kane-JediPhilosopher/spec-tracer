"""The structure check on a real package not written for these tests.

itsdangerous 2.2.0 (BSD-3-Clause) is not kept in this repository. Fetch it into
.external/itsdangerous (see docs/VALIDATION.md); without it these tests are skipped.
"""
import os
import unittest
from pathlib import Path
from unittest import mock

from spectracer.check import check

from default_source import setUpModule, tearDownModule      # without mypy: tests that need the default source are skipped

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / ".external" / "itsdangerous" / "src" / "itsdangerous"
FIXTURES = ROOT / "tests" / "fixtures" / "real"
P = "itsdangerous."
# Run 23 added links read from the results of calls (itsdangerous: one, TimedSerializer to Signer) and lists calls
# of the package's own functions whose result has no type. The tests marked with this hold for the facts of
# Run 22; what the default gives now is asserted in test_helpers.py (class RealCode).
AS_AFTER_RUN_22 = mock.patch.dict(os.environ, {"SPECTRACER_CALL_RESULTS": "off"})


@unittest.skipUnless(PACKAGE.exists(), "itsdangerous is not fetched")
class Itsdangerous(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.good = (FIXTURES / "itsdangerous.mmd").read_text(encoding="utf-8")

    @AS_AFTER_RUN_22
    def test_corrected_diagram_conforms_and_covers_every_class(self):
        r = check(self.good, PACKAGE)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["coverage"], {"drawn": 18, "total": 18, "not_drawn": []})
        # Since Run 15 the list depends on the source of class links. The extractor lists unresolved names only;
        # mypy also lists calls on values it cannot type: here the two calls of self.digest_method in Signer.
        if r["facts_source"]["tool"] == "spectracer.extract":
            self.assertEqual(r["unknown"], [])
        else:
            self.assertEqual([(u["from"], u["why"], u["text"], u["line"]) for u in r["unknown"]],
                             [("itsdangerous.signer.Signer", "call on unknown type", "self.digest_method", 201),
                              ("itsdangerous.signer.Signer", "call on unknown type", "self.digest_method", 204)])

    @AS_AFTER_RUN_22
    def test_first_draft_has_exactly_the_ten_omissions(self):
        r = check((FIXTURES / "itsdangerous.first-draft.mmd").read_text(encoding="utf-8"), PACKAGE)
        self.assertEqual(r["hallucinations"], {"classes": [], "inherits": [], "uses": []})
        self.assertEqual(len(r["omissions"]["uses"]), 10)
        self.assertEqual(r["omissions"]["inherits"], [])

    def test_planted_hallucinations(self):
        cases = {
            "class Encryptor": ("classes", "Encryptor"),
            "Signer <|-- Serializer": ("inherits", [P + "serializer.Serializer", P + "signer.Signer"]),
            "TimestampSigner <|-- Signer": ("inherits", [P + "signer.Signer", P + "timed.TimestampSigner"]),      # backwards
            "BadPayload ..> Serializer": ("uses", [P + "exc.BadPayload", P + "serializer.Serializer"]),          # backwards
            "NoneAlgorithm ..> Signer": ("uses", [P + "signer.NoneAlgorithm", P + "signer.Signer"]),
            "BadHeader --|> BadPayload": ("inherits", [P + "exc.BadHeader", P + "exc.BadPayload"]),
        }
        for line, (kind, expected) in cases.items():
            with self.subTest(planted=line):
                r = check(self.good + "    " + line + "\n", PACKAGE)
                self.assertFalse(r["conforms"])
                self.assertEqual(r["hallucinations"][kind], [expected])

    @AS_AFTER_RUN_22
    def test_planted_omissions(self):
        cases = {
            "Serializer <|-- TimedSerializer": ("inherits", [P + "timed.TimedSerializer", P + "serializer.Serializer"]),   # generic base
            "Signer <|-- TimestampSigner": ("inherits", [P + "timed.TimestampSigner", P + "signer.Signer"]),
            "Serializer ..> Signer": ("uses", [P + "serializer.Serializer", P + "signer.Signer"]),
            "URLSafeSerializerMixin ..> _CompactJSON": ("uses", [P + "url_safe.URLSafeSerializerMixin", P + "_json._CompactJSON"]),
        }
        for fragment, (kind, expected) in cases.items():
            with self.subTest(removed=fragment):
                kept = [l for l in self.good.splitlines() if fragment not in l]
                self.assertEqual(len(kept), len(self.good.splitlines()) - 1)
                # both ends stay drawn, so the missing link is inside the diagram's scope
                ends = "".join(f"    class {name}\n" for name in fragment.replace("<|--", " ").replace("..>", " ").split())
                r = check("\n".join(kept) + "\n" + ends, PACKAGE)
                self.assertFalse(r["conforms"])
                self.assertEqual([o["edge"] for o in r["omissions"][kind]], [expected])
                self.assertTrue(r["omissions"][kind][0]["at"].startswith("itsdangerous/"))


CACHETOOLS = ROOT / ".external" / "cachetools" / "src" / "cachetools"


@unittest.skipUnless(CACHETOOLS.exists(), "cachetools is not fetched")
class Cachetools(unittest.TestCase):
    """The first drafts from Run 5, kept as drawn. They gave 17 false alarms before the fixes."""

    def test_first_draft_class_diagram(self):
        r = check((FIXTURES / "cachetools.classes.first-draft.mmd").read_text(encoding="utf-8"), CACHETOOLS)
        self.assertTrue(r["conforms"], r)
        self.assertEqual((r["coverage"]["drawn"], r["coverage"]["total"]), (15, 15))

    def test_first_draft_module_diagram(self):
        r = check((FIXTURES / "cachetools.modules.first-draft.mmd").read_text(encoding="utf-8"), CACHETOOLS)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["coverage"]["not_drawn"], [])

    def test_planted_errors_still_caught(self):
        good = (FIXTURES / "cachetools.classes.first-draft.mmd").read_text(encoding="utf-8")
        r = check(good + "    TTLCache <|-- LRUCache\n    FIFOCache ..> _Link\n    class Evictor\n", CACHETOOLS)
        self.assertFalse(r["conforms"])
        self.assertEqual(r["hallucinations"]["classes"], ["Evictor"])
        self.assertEqual(len(r["hallucinations"]["inherits"]), 1)
        # Since Run 8: FIFOCache has call sites the extractor cannot resolve, so the false "uses"
        # arrow from it is no longer an error; it is listed as not confirmed, never as confirmed.
        self.assertEqual(r["hallucinations"]["uses"], [])
        self.assertEqual(r["cannot_confirm"]["uses"], [["cachetools.FIFOCache", "cachetools.TTLCache._Link"]])
        self.assertEqual(r["outcomes"]["confirmed"], 13)        # the 13 arrows of the first draft, and no other
        kept = "\n".join(l for l in good.splitlines() if "TTLCache ..> _Link" not in l) + "\n    class _Link\n"
        self.assertEqual([o["edge"][1] for o in check(kept, CACHETOOLS)["omissions"]["uses"]], ["cachetools.TTLCache._Link"])


TINYDB = ROOT / ".external" / "tinydb" / "tinydb"


@unittest.skipUnless(TINYDB.exists(), "tinydb is not fetched")
class Tinydb(unittest.TestCase):
    """The first drafts from Run 6 (held out then), kept as drawn."""

    @AS_AFTER_RUN_22
    @mock.patch.dict(os.environ, {"SPECTRACER_STATE_TYPES": "off"})      # the facts before Run 27; what the default gives now: test_types.py (class Repinned)
    def test_class_diagram_has_only_the_true_finding(self):
        r = check((FIXTURES / "tinydb.classes.first-draft.mmd").read_text(encoding="utf-8"), TINYDB)
        # Since Run 8: TinyDB's base is the variable TableBase, which the extractor cannot resolve,
        # so "TinyDB inherits Table" is no longer an error. It is listed as not confirmed.
        self.assertEqual(r["hallucinations"], {"classes": [], "inherits": [], "uses": []})
        self.assertEqual(r["cannot_confirm"], {"inherits": [["tinydb.database.TinyDB", "tinydb.table.Table"]], "uses": []})
        self.assertEqual(r["outcomes"], {"confirmed": 14, "not_found": 0, "cannot_confirm": 1})
        self.assertTrue(r["conforms"])
        self.assertEqual(r["omissions"], {"inherits": [], "uses": []})
        # Since Run 15 the list depends on the source of class links: mypy also lists what it cannot type
        # (18 calls on unknown types and 1 annotation, on 5 classes). The unresolved base is listed by both.
        self.assertEqual([(u["from"], u["text"]) for u in r["unknown"] if u["kind"] == "inherits"], [("tinydb.database.TinyDB", "TableBase")])
        if r["facts_source"]["tool"] == "spectracer.extract":
            self.assertEqual([(u["from"], u["text"]) for u in r["unknown"]], [("tinydb.database.TinyDB", "TableBase")])
        else:
            others = [u for u in r["unknown"] if u["kind"] != "inherits"]
            self.assertEqual(sorted({u["why"] for u in others}), ["call on unknown type", "unresolved annotation"])
            self.assertEqual((len(others), len({u["from"] for u in others})), (19, 5))

    def test_module_diagram(self):
        r = check((FIXTURES / "tinydb.modules.first-draft.mmd").read_text(encoding="utf-8"), TINYDB)
        self.assertTrue(r["conforms"], r)
        self.assertEqual(r["coverage"], {"drawn": 10, "total": 10, "not_drawn": []})


if __name__ == "__main__":
    unittest.main()
