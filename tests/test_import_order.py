"""D15: the corpus splitter keeps the caller's import order (the server side, a session keeps it,
is in the IPS repository's tests/test_import_order.py)."""

from __future__ import annotations

from evaluation.scripts.theory_splitter import extract_imports

CART = [
    "HOL-Combinatorics.Transposition",
    "HOL-Analysis.Finite_Cartesian_Product",
    "HOL-Analysis.Linear_Algebra",
]


def test_the_splitter_keeps_the_header_order():
    header = (
        'theory Cartesian_Space\n  imports\n    "HOL-Combinatorics.Transposition"\n'
        '    "HOL-Analysis.Finite_Cartesian_Product"\n'
        '    "HOL-Analysis.Linear_Algebra"\n    "HOL-Analysis.Linear_Algebra"\nbegin\nend\n'
    )
    assert extract_imports(header) == CART
