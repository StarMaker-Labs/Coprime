"""A second source for the reference labels, derived without reading the first.

Issue #11 (Amanda Novak): every label we have comes from the founder's practice script
in leetcode/, through evals/reference.py. If that file were wrong, we would be wrong in
exact agreement with it, and APEX-Q would still read 1.000.

This file does not import that script, coprime.basis, or anything in coprime/. It derives
the labels by a different method: two countdown wheels, no modulo, no division, no string
multiplication. Then it compares, over a horizon much longer than the canonical one.

If the two sources disagree (response plan by Amanda Novak, Safety):
1. Do not edit `leetcode/`, `evals/reference.py`, or this file. Whichever side is edited
   to make the test pass destroys the only evidence we have.
2. Preserve the failing output as attached, unedited, including the `diff` list.
3. Open a B-5 finding. Severity High. State which side moved, and when.
4. Until Safety has decided, treat the reference output as unattested, and therefore the
   conformance result and APEX-Q with it. Conformance is not a verdict that day.
5. Conformance cannot arbitrate. It checks the pipeline against the same file that this
   test does not import. Agreement with conformance is agreement with the suspect side.

The digest below pins a value derived from the suspect file. It is a change detector,
not an independent attestation. Only the wheel comparison is independent.

Second reader of wheel_labels, checked against the spec and not against these tests:
  2027-01-02  Amanda Novak (last edited by Yvan Keller)
At each review of this file, the wheel is re-checked against the spec, and the person
checking must not be the person who last edited it. Add a line above when you do.

Run from the repository root: python3 -m unittest tests.test_reference_independent
"""
import hashlib
import unittest

from evals.reference import labels

# Long enough to cover every phase of both wheels many times over.
HORIZON = 10_000

# The 100 canonical labels, newline-joined, as sha256. Pinned 2027-01-02 from
# evals.reference.labels(1, 100). If this moves, the source moved.
CANONICAL_DIGEST = "5c03c5d18439e2580408f2cb2b4c46c492637d0e816612d3af0c527c89ab576e"


def wheel_labels(stop: int) -> dict[int, str]:
    """Labels for 1..stop from two countdown wheels, of length three and five."""
    out = {}
    three, five = 3, 5
    for n in range(1, stop + 1):
        three -= 1
        five -= 1
        word = ""
        if three == 0:
            word += "Fizz"
            three = 3
        if five == 0:
            word += "Buzz"
            five = 5
        out[n] = word or str(n)
    return out


class IndependentReferenceTest(unittest.TestCase):
    def test_sources_agree_over_long_horizon(self):
        ours, theirs = wheel_labels(HORIZON), labels(1, HORIZON)
        diff = [(n, ours[n], theirs[n]) for n in ours if ours[n] != theirs[n]]
        self.assertEqual(
            diff, [],
            f"{len(diff)} of {HORIZON} labels disagree (n, independent, reference), "
            f"first few: {diff[:5]}. See this file's docstring before touching anything.",
        )

    def test_canonical_labels_have_not_moved(self):
        got = hashlib.sha256("\n".join(labels(1, 100).values()).encode()).hexdigest()
        self.assertEqual(got, CANONICAL_DIGEST, "the reference labels for 1..100 changed")

    def test_independent_source_is_not_trivially_the_same(self):
        # The wheel must produce all four kinds of label, or agreement means nothing.
        kinds = {("Fizz" in w) + 2 * ("Buzz" in w) for w in wheel_labels(15).values()}
        self.assertEqual(kinds, {0, 1, 2, 3})


if __name__ == "__main__":
    unittest.main()
