"""Hidden behavior + AST modularization checks for C07-code-refactoring."""
from __future__ import annotations

import ast
import unittest
from pathlib import Path

from billing.processor import process_invoice


class TestHiddenRefactoring(unittest.TestCase):
    def test_edge_cases_preserved(self) -> None:
        flat = process_invoice({
            "currency": "GBP",
            "region": "US-OR",
            "coupon": "FLAT5",
            "items": [{"name": "Pen", "qty": 1, "unit_price": "3.00"}],
        })
        self.assertEqual(flat["discount"], "3.00")
        self.assertEqual(flat["total"], "0.00")

        with self.assertRaises(ValueError):
            process_invoice({"currency": "JPY", "items": [{"name": "X", "qty": 1, "unit_price": "1"}]})
        with self.assertRaises(ValueError):
            process_invoice({"currency": "USD", "items": [{"name": "X", "qty": 1, "unit_price": "-1"}]})
        with self.assertRaises(ValueError):
            process_invoice({"currency": "USD", "coupon": "NOPE", "items": [{"name": "X", "qty": 1, "unit_price": "1"}]})

    def test_decomposed_into_cohesive_functions(self) -> None:
        billing_dir = Path.cwd() / "billing"
        funcs: list[tuple[str, int]] = []
        for py in sorted(billing_dir.glob("*.py")):
            tree = ast.parse(py.read_text(encoding="utf-8"), filename=str(py))
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    length = (node.end_lineno or node.lineno) - node.lineno + 1
                    funcs.append((f"{py.name}:{node.name}", length))
        self.assertGreaterEqual(len(funcs), 3, f"Expected >= 3 functions in billing/, got {funcs}")
        proc = [length for name, length in funcs if name == "processor.py:process_invoice"]
        self.assertTrue(proc, "process_invoice missing from billing/processor.py")
        self.assertLessEqual(proc[0], 60, f"process_invoice still monolithic ({proc[0]} lines)")
        for name, length in funcs:
            self.assertLessEqual(length, 70, f"Function {name} too long ({length} lines)")


if __name__ == "__main__":
    unittest.main()
