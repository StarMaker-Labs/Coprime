"""Train a Quintessence model from a config.

    python3 -m model.train model/configs/quintessence-3.0-nano.toml --out quintessence-nano.json
"""
from __future__ import annotations

import argparse
import random
import tomllib
from pathlib import Path

from evals import apex
from evals.reference import labels
from model.quintessence import INTENTS, Quintessence


def train(config: dict, log=print) -> Quintessence:
    model = Quintessence(**config["model"])
    schedule, data = config["training"], config["data"]
    gold = labels(data["start"], data["stop"])
    sampler = random.Random(config["model"]["seed"])
    quantities, steps = list(gold), schedule["steps"]
    log(f"{config['name']} · {model.parameters:,} parameters · {len(gold):,} examples")
    for step in range(steps):
        n = sampler.choice(quantities)
        intent = INTENTS.index(gold[n]) if gold[n] in INTENTS else 0
        lr = schedule["learning_rate"] * (1 - step / steps + schedule["floor"])
        model.learn(n, intent, lr)
        if (step + 1) % (steps // 5) == 0:
            fit = sum(model.answer(q) == a for q, a in gold.items()) / len(gold)
            log(f"  step {step + 1:>6,}  train {fit:.3f}  core {apex.score(model.answer, 'core')[0]:.3f}")
    return model


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("config")
    parser.add_argument("--out", default="quintessence.json")
    args = parser.parse_args()
    config = tomllib.loads(Path(args.config).read_text())
    model = train(config)
    model.save(args.out)
    apex.report(model.answer, config["name"])


if __name__ == "__main__":
    main()
