"""Quintessence: a looped, norm-preserving sequence model over digits. Pure Python, no autograd.

Each digit token owns a transition operator. The model reads a quantity left to right,
rotating a latent state on the unit sphere, and decodes an intent from where it lands.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

INTENTS = ("quantity", "Fizz", "Buzz", "FizzBuzz")  # "quantity": repeat the input


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


class Quintessence:
    def __init__(self, width: int = 16, seed: int = 0, temperature: float = 0.25):
        r = random.Random(seed)
        self.width, self.scale = width, 1 / temperature
        self.operators = [[[r.gauss(0, 0.3) + (i == j) for j in range(width)] for i in range(width)]
                          for _ in range(10)]
        self.readout = [[r.gauss(0, 0.3) for _ in range(width)] for _ in INTENTS]
        self.origin = [r.gauss(0, 1 / math.sqrt(width)) for _ in range(width)]

    @property
    def parameters(self) -> int:
        return 10 * self.width ** 2 + len(INTENTS) * self.width + self.width

    def forward(self, n: int):
        """Returns (digits, latent trajectory, intent distribution)."""
        digits, path = [int(c) for c in str(n)], [self.origin]
        for d in digits:
            z = [_dot(row, path[-1]) for row in self.operators[d]]
            norm = math.sqrt(_dot(z, z) + 1e-9)
            path.append([v / norm for v in z])
        logits = [self.scale * _dot(row, path[-1]) for row in self.readout]
        top = max(logits)
        weights = [math.exp(v - top) for v in logits]
        total = sum(weights)
        return digits, path, [w / total for w in weights]

    def answer(self, n: int) -> str:
        probs = self.forward(n)[2]
        intent = INTENTS[probs.index(max(probs))]
        return str(n) if intent == "quantity" else intent

    def learn(self, n: int, intent: int, lr: float) -> None:
        """One step of stochastic gradient descent, backpropagated through the trajectory."""
        digits, path, probs = self.forward(n)
        error = [self.scale * (p - (k == intent)) for k, p in enumerate(probs)]
        grad = [sum(e * row[i] for e, row in zip(error, self.readout)) for i in range(self.width)]
        self.readout = [[w - lr * e * h for w, h in zip(row, path[-1])] for e, row in zip(error, self.readout)]
        for step in range(len(digits) - 1, -1, -1):
            before, after, op = path[step], path[step + 1], self.operators[digits[step]]
            z = [_dot(row, before) for row in op]
            norm, radial = math.sqrt(_dot(z, z) + 1e-9), _dot(after, grad)
            tangent = [(g - radial * a) / norm for g, a in zip(grad, after)]
            grad = [sum(op[j][i] * tangent[j] for j in range(self.width)) for i in range(self.width)]
            self.operators[digits[step]] = [[w - lr * t * h for w, h in zip(row, before)]
                                            for t, row in zip(tangent, op)]

    def save(self, path) -> None:
        Path(path).write_text(json.dumps({k: getattr(self, k) for k in
                                          ("width", "scale", "operators", "readout", "origin")}))

    @classmethod
    def load(cls, path) -> "Quintessence":
        model = cls(width=1)
        model.__dict__.update(json.loads(Path(path).read_text()))
        return model
