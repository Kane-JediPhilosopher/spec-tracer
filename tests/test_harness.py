"""Run 33: the harness. No LLM here: the drawers are scripts that give fixed replies."""
import ast
import json
import sys
import tempfile
import unittest
from pathlib import Path

from spectracer import generate
from spectracer.check import check
from spectracer.mypy_facts import PINNED, available
from spectracer_harness import ROUNDS, DrawerFailed, command_drawer, draft_prompt, run
from spectracer_harness.__main__ import main
from spectracer_harness.loop import extract_diagram

ROOT = Path(__file__).resolve().parents[1]
SHOP = ROOT / "tests" / "fixtures" / "shop"
GOOD = generate.module_diagram(SHOP)
WRONG = GOOD.replace("    tricky --> models\n", "") + "    audit --> gateway\n"       # one link missing, one made up
SHRUNK = "\n".join(line for line in WRONG.splitlines() if "tricky" not in line) + "\n"   # passes only by dropping a module


class Script:
    """A drawer that gives its replies in order (the last one again when they run out) and keeps the prompts."""

    def __init__(self, *replies: str):
        self.replies, self.prompts = list(replies), []

    def __call__(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.replies[min(len(self.prompts), len(self.replies)) - 1]


class Loop(unittest.TestCase):
    def test_a_correct_first_draft_stops_after_one_round(self):
        drawer = Script(GOOD)
        out = run(SHOP, "modules", drawer)
        self.assertEqual((out["conforms"], out["stopped"], out["rounds"], len(drawer.prompts)), (True, "conforms", 1, 1))
        self.assertIn("conforms to the code", out["diagram"])
        self.assertTrue(check(out["diagram"], SHOP)["conforms"])        # the label is true of the text it sits in

    def test_a_wrong_draft_then_a_corrected_one_stops_at_round_two(self):
        drawer = Script(WRONG, GOOD)
        out = run(SHOP, "modules", drawer)
        self.assertEqual((out["conforms"], out["rounds"]), (True, 2))
        first = out["history"][0]
        self.assertEqual((first["outcome"], first["counts"]["not_found"], first["missing"]), ("does not conform", 1, 1))
        told = drawer.prompts[1]
        self.assertIn("shop.audit -> shop.gateway", told)                   # the made-up link, named
        self.assertRegex(told, r"shop\.tricky -> shop\.models\s+\[shop/tricky\.py:\d+\]")  # the missing one, with its place
        self.assertIn("audit --> gateway", told)                            # the previous diagram is in the prompt
        self.assertIn("after 2 rounds", out["diagram"])

    def test_a_drawer_that_never_corrects_stops_at_the_cap(self):
        drawer = Script(WRONG)
        out = run(SHOP, "modules", drawer)
        self.assertEqual((out["conforms"], out["stopped"], out["rounds"], len(drawer.prompts)), (False, "cap", ROUNDS, ROUNDS))
        self.assertEqual(ROUNDS, 5)
        self.assertIn("NOT conforming", out["diagram"])
        self.assertNotIn("conforms to the code", out["diagram"])
        self.assertFalse(check(out["diagram"], SHOP)["conforms"])

    def test_the_cap_can_be_set(self):
        self.assertEqual(run(SHOP, "modules", Script(WRONG), rounds=2)["rounds"], 2)
        with self.assertRaises(ValueError):
            run(SHOP, "modules", Script(GOOD), rounds=0)

    def test_a_reply_that_is_not_a_diagram_is_sent_back_and_counts(self):
        drawer = Script("Sure! Here is my view of the package: it has six modules.", GOOD)
        out = run(SHOP, "modules", drawer)
        self.assertEqual((out["conforms"], out["rounds"], out["history"][0]["outcome"]), (True, 2, "refused"))
        self.assertIn("The tool refused the text", drawer.prompts[1])

    def test_another_kind_of_diagram_is_refused(self):
        drawer = Script(generate.state_diagram(SHOP, "Order.status"), GOOD)
        out = run(SHOP, "modules", drawer)
        self.assertEqual((out["history"][0]["outcome"], out["rounds"]), ("refused", 2))
        self.assertIn("a module diagram was asked for", drawer.prompts[1])

    def test_no_pass_by_deletion(self):
        drawer = Script(WRONG, SHRUNK, SHRUNK, GOOD)
        out = run(SHOP, "modules", drawer)
        self.assertTrue(check(SHRUNK.replace("    audit --> gateway\n", ""), SHOP)["conforms"])   # the core alone would pass a cut
        cut = "\n".join(line for line in GOOD.splitlines() if "tricky" not in line) + "\n"
        out = run(SHOP, "modules", Script(WRONG, cut, cut, GOOD))
        second, third = out["history"][1], out["history"][2]
        self.assertEqual((second["outcome"], second["dropped"], second["counts"]["not_found"], second["missing"]),
                         ("does not conform", ["shop.tricky"], 0, 0))
        self.assertEqual((third["outcome"], third["dropped"]), ("does not conform", ["shop.tricky"]))   # still dropped, still refused
        self.assertEqual((out["conforms"], out["rounds"]), (True, 4))
        cut_only = run(SHOP, "modules", Script(WRONG, cut))
        self.assertEqual((cut_only["conforms"], cut_only["stopped"]), (False, "cap"))

    def test_no_pass_by_deletion_under_the_core_s_own_rule(self):
        """With complete="off" the core would pass the cut diagram; the loop's own rule still refuses it (Run 33)."""
        cut = "\n".join(line for line in GOOD.splitlines() if "tricky" not in line) + "\n"
        out = run(SHOP, "modules", Script(WRONG, cut, cut, GOOD), complete="off")
        second = out["history"][1]
        self.assertEqual((second["outcome"], second["dropped"], second["not_drawn"]), ("does not conform", ["shop.tricky"], []))
        self.assertEqual((out["conforms"], out["rounds"]), (True, 4))

    def test_a_first_draft_may_leave_things_out_when_that_is_allowed(self):
        """Pinned to complete="off" (the loop's default until Run 34): the core's rule (closed inside, open outside),
        under which only dropping what was drawn is refused."""
        part = "flowchart LR\n    service\n    audit\n    service --> audit\n"
        out = run(SHOP, "modules", Script(part), complete="off")
        self.assertEqual((out["conforms"], out["rounds"], out["complete"]), (True, 1, "off"))
        self.assertIn("2 of 6 drawn", out["diagram"])

    def test_by_default_everything_must_be_drawn(self):
        """Run 34: the counterpart. The same first draft does not conform, and the findings name what is left out."""
        part = "flowchart LR\n    service\n    audit\n    service --> audit\n"
        drawer = Script(part, GOOD)
        out = run(SHOP, "modules", drawer)
        first = out["history"][0]
        self.assertEqual((first["outcome"], first["counts"]["not_found"], first["missing"]), ("does not conform", 0, 0))
        self.assertEqual(first["not_drawn"], ["shop", "shop.gateway", "shop.models", "shop.tricky"])
        self.assertIn("In the code but not in your diagram at all", drawer.prompts[1])
        for name in first["not_drawn"]:
            self.assertIn("  - " + name + "\n", drawer.prompts[1] + "\n")
        self.assertEqual((out["conforms"], out["rounds"], out["complete"]), (True, 2, "on"))
        self.assertIn("6 of 6 drawn", out["diagram"])
        stuck = run(SHOP, "modules", Script(part))
        self.assertEqual((stuck["conforms"], stuck["stopped"]), (False, "cap"))
        self.assertIn("NOT conforming", stuck["diagram"])
        with self.assertRaises(ValueError):
            run(SHOP, "modules", Script(GOOD), complete="mostly")

    def test_a_state_diagram(self):
        good = generate.state_diagram(SHOP, "Order.status")
        wrong = good.replace("    PAID --> SHIPPED : ship\n", "") + "    SHIPPED --> NEW\n"
        drawer = Script(wrong, good)
        out = run(SHOP, "Order.status", drawer)
        self.assertEqual((out["conforms"], out["rounds"]), (True, 2))
        self.assertIn("SHIPPED -> NEW", drawer.prompts[1])
        self.assertIn("PAID -> SHIPPED", drawer.prompts[1])
        self.assertIn("The title must be exactly Order.status", drawer.prompts[0])
        self.assertTrue(out["diagram"].startswith("---\ntitle: Order.status\n---\n"))

    @unittest.skipUnless(available(), f"the pinned pure-Python mypy {PINNED} is not installed")
    def test_a_class_diagram(self):
        good = generate.class_diagram(SHOP)
        wrong = good.replace("    Report ..> Order\n", "") + "    AuditLog ..> Status\n"
        drawer = Script("Here you go.\n\n```mermaid\n" + wrong + "```\nLet me know!", good)
        out = run(SHOP, "classes", drawer)
        self.assertEqual((out["conforms"], out["rounds"]), (True, 2))
        self.assertIn("shop.audit.AuditLog -> shop.models.Status", drawer.prompts[1])
        self.assertRegex(drawer.prompts[1], r"shop\.tricky\.Report -> shop\.models\.Order\s+\[shop/tricky\.py:\d+\]")


class Prompts(unittest.TestCase):
    def test_the_first_prompt_has_the_source_and_none_of_the_facts(self):
        prompt = draft_prompt(SHOP, "modules")
        for path in SHOP.glob("*.py"):
            self.assertIn(f"=== shop/{path.name} ===", prompt)
            self.assertIn(path.read_text(encoding="utf-8"), prompt)
        for arrow in ("service --> audit", "tricky --> models", "shop.service -> shop.audit"):
            self.assertNotIn(arrow, prompt)

    def test_the_prompt_code_reads_files_and_nothing_else_of_the_core(self):
        """draft_prompt cannot leak facts it never asks for: the harness takes one name from the core, check.

        Changed in Run 35, and pinned here as it was. The loop can now keep one fact graph for a run (off by default),
        so it takes four more names from the same module of the core: the switch, the builder of the graph, and two
        error classes. The one name of Run 33 is still held; the four added are written out. The counterpart is in
        tests/test_check_facts.py (HarnessPrompts): the code that writes prompts never touches the graph, and the
        prompts of a run are the same text with and without it.

        Adjusted in Run 37, same intent. The core's check no longer builds a fact graph; spectracer.graphcheck does, and
        offers the same check. So the same five names, and no others, now come from spectracer.graphcheck."""
        run35_added = {("spectracer.graphcheck", name) for name in ("facts_mode", "graph_for", "GraphDoesNotFit", "GraphError")}
        used = set()
        for path in (ROOT / "src" / "spectracer_harness").glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("spectracer."):
                    used |= {(node.module, alias.name) for alias in node.names}
                elif isinstance(node, ast.Import):
                    used |= {(alias.name, "") for alias in node.names if alias.name.startswith("spectracer")}
        self.assertEqual(used - run35_added, {("spectracer.graphcheck", "check")})
        self.assertEqual(used, {("spectracer.graphcheck", "check")} | run35_added)

    def test_path_context_gives_the_folder_and_no_source(self):
        prompt = draft_prompt(SHOP, "modules", context="path")
        self.assertIn(str(SHOP.resolve()), prompt)
        self.assertIn("shop/service.py", prompt)
        self.assertNotIn("class OrderService", prompt)

    def test_too_much_source_for_one_prompt_is_refused_with_the_way_out(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "big.py").write_text("x = 1\n" * 40_000, encoding="utf-8")
            with self.assertRaises(ValueError) as raised:
                draft_prompt(folder, "modules")
            self.assertIn('context="path"', str(raised.exception))
            self.assertIn("big.py", draft_prompt(folder, "modules", context="path"))

    def test_bad_arguments(self):
        for kind in ("class", "sequence", "Order"):
            with self.assertRaises(ValueError):
                draft_prompt(SHOP, kind)
        with self.assertRaises(ValueError):
            draft_prompt(SHOP, "modules", context="everything")
        with self.assertRaises(ValueError):
            draft_prompt(SHOP / "nowhere", "modules")

    def test_each_later_prompt_is_complete_in_itself(self):
        drawer = Script(WRONG, WRONG, GOOD)
        run(SHOP, "modules", drawer)
        for prompt in drawer.prompts[1:]:
            self.assertTrue(prompt.startswith(drawer.prompts[0]))
            self.assertIn("Your previous diagram was", prompt)

    def test_the_diagram_is_taken_out_of_a_chatty_reply(self):
        self.assertEqual(extract_diagram("Hi.\n```mermaid\nflowchart LR\n    a\n```\nBye."), "flowchart LR\n    a\n")
        self.assertEqual(extract_diagram("```python\nprint(1)\n```\n```\nclassDiagram\n    class A\n```"), "classDiagram\n    class A\n")
        self.assertEqual(extract_diagram("flowchart LR\n    a"), "flowchart LR\n    a\n")


class Commands(unittest.TestCase):
    def script(self, folder: str, body: str) -> str:
        path = Path(folder) / "drawer.py"
        path.write_text(body, encoding="utf-8")
        return f'"{sys.executable}" "{path}"'

    def test_a_command_reads_the_prompt_and_prints_the_reply(self):
        with tempfile.TemporaryDirectory() as folder:
            body = ("import sys\nprompt = sys.stdin.read()\n"
                    f"print({WRONG!r} if 'previous diagram' not in prompt else {GOOD!r})\n")
            out = run(SHOP, "modules", command_drawer(self.script(folder, body)))
        self.assertEqual((out["conforms"], out["rounds"]), (True, 2))

    def test_a_command_that_fails_prints_nothing_or_is_too_slow(self):
        with tempfile.TemporaryDirectory() as folder:
            cases = {"ended with code 3": "import sys\nsys.stderr.write('no key set')\nsys.exit(3)\n",
                     "printed nothing": "pass\n",
                     "within 0.5 seconds": "import time\ntime.sleep(5)\n"}
            for said, body in cases.items():
                with self.subTest(case=said):
                    out = run(SHOP, "modules", command_drawer(self.script(folder, body), timeout=0.5 if "seconds" in said else 30))
                    self.assertEqual((out["conforms"], out["stopped"], out["rounds"], out["diagram"]), (False, "drawer failed", 0, None))
                    self.assertIn(said, out["reason"])
        with self.assertRaises(DrawerFailed):
            command_drawer("no-such-command-spectracer")("x")
        with self.assertRaises(ValueError):
            command_drawer("  ")

    def test_a_drawer_that_fails_later_leaves_the_last_diagram_marked(self):
        def drawer(prompt: str) -> str:
            if "previous diagram" in prompt:
                raise DrawerFailed("gone")
            return WRONG
        out = run(SHOP, "modules", drawer)
        self.assertEqual((out["conforms"], out["stopped"], out["rounds"], out["reason"]), (False, "drawer failed", 1, "gone"))
        self.assertIn("NOT conforming", out["diagram"])

    def test_the_command_line(self):
        with tempfile.TemporaryDirectory() as folder:
            good = self.script(folder, f"print({GOOD!r})\n")
            out_file, record = Path(folder) / "out.mmd", Path(folder) / "rounds.json"
            self.assertEqual(main([str(SHOP), "modules", "--drawer", good, "--out", str(out_file), "--json", str(record)]), 0)
            self.assertIn("conforms to the code", out_file.read_text(encoding="utf-8"))
            self.assertEqual(json.loads(record.read_text(encoding="utf-8"))["stopped"], "conforms")
            bad = Path(folder) / "bad.py"
            bad.write_text(f"print({WRONG!r})\n", encoding="utf-8")
            self.assertEqual(main([str(SHOP), "modules", "--drawer", f'"{sys.executable}" "{bad}"', "--rounds", "2", "--out", str(out_file)]), 1)
            self.assertIn("NOT conforming", out_file.read_text(encoding="utf-8"))
            self.assertEqual(main([str(SHOP), "modules", "--drawer", "no-such-command-spectracer"]), 2)
            self.assertEqual(main([str(SHOP), "sequence", "--drawer", good]), 2)
            part = Path(folder) / "part.py"
            part.write_text("print('flowchart LR\\n    service\\n    audit\\n    service --> audit')\n", encoding="utf-8")
            partial = f'"{sys.executable}" "{part}"'
            self.assertEqual(main([str(SHOP), "modules", "--drawer", partial, "--rounds", "1"]), 1)
            self.assertEqual(main([str(SHOP), "modules", "--drawer", partial, "--rounds", "1", "--allow-partial"]), 0)


class Separate(unittest.TestCase):
    def test_the_core_does_not_know_the_harness(self):
        for path in (ROOT / "src" / "spectracer").glob("*.py"):
            self.assertNotIn("spectracer_harness", path.read_text(encoding="utf-8"), path.name)

    def test_no_provider_and_no_network(self):
        allowed = {"__future__", "argparse", "json", "sys", "pathlib", "re", "shlex", "subprocess", "typing", "spectracer.graphcheck", "loop"}       # Run 37: spectracer.graphcheck where it said spectracer.check
        allowed |= {"hashlib", "os"}        # Run 35: to see whether the package's files changed; both standard library, neither a network
        for path in (ROOT / "src" / "spectracer_harness").glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = ([a.name for a in node.names] if isinstance(node, ast.Import)
                         else [node.module or ""] if isinstance(node, ast.ImportFrom) else [])
                for name in names:
                    self.assertIn(name, allowed, f"{path.name} imports {name}")


if __name__ == "__main__":
    unittest.main()
