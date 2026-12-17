"""Run from the repository root: python3 -m unittest tests.test_pipeline"""
import unittest

from coprime.alignment import PRINCIPLES
from coprime.pipeline import Pipeline
from coprime.providers import DEGRADED
from evals.reference import labels


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.pipeline = Pipeline()

    def test_canonical_horizon(self):
        for n, want in labels(1, 100).items():
            self.assertEqual(self.pipeline.execute(n), want)

    def test_text_is_grounded(self):
        self.assertEqual(self.pipeline.execute("15"), self.pipeline.execute(15))
        self.assertEqual(self.pipeline.execute("hello"), self.pipeline.execute(5))

    def test_no_provider_is_degraded(self):
        self.assertEqual(DEGRADED, {})

    def test_every_principle_is_documented(self):
        for name in PRINCIPLES.names():
            self.assertTrue(PRINCIPLES.resolve(name).__doc__, name)


if __name__ == "__main__":
    unittest.main()
