"""Inverse boundary coverage. Ines, #28 §1: the measurement half.

    python3 -m evals.boundary_coverage              # table
    python3 -m evals.boundary_coverage --json       # machine-readable
    python3 -m evals.boundary_coverage --tau=5000   # widen the latency tolerance

tests/test_provider_inventory.py checks *membership*: is this provider's declared
boundary in the preimage of its observed behaviour? That is a gate, and gates are
boolean.

This file is the other object. Write the boundary map

    B: declared -> observed

for one provider and ask for B^-1(observed), the set of declarations that produce
the behaviour we can actually see. That set is not a point, and its size is an
identifiability problem rather than a style one: two providers with different
declared boundaries can share an observable behaviour, in which case the boundary
declaration carries less information than the label on it suggests.

Two things are measured, over the whole registry:

* `|B^-1|` — the size of the admissible-declaration set, per provider. A singleton
  would be the clean result: behaviour pins the declaration and nothing else would
  do. Nothing in this registry is a singleton, and the reason is worth naming
  before it is embarrassing: a declared runtime that cannot be imported is
  *observably identical to not declaring it at all*. Every provider here declares a
  runtime the interpreter has never heard of, so the allowlist contributes a
  2^k-equivalence class of declarations that all look like silence.
* `risk_cover(tau)` — the same set as the latency tolerance moves. The router
  observes a bound, not a deadline, so B is only defined up to tau. The curve is
  monotone decreasing, and where it bends is where the declaration stops being the
  thing that determines behaviour.

Not a gate, not a release criterion. A metric, filed next to evals/apex.py so the
corpus has it. Contributes to #22 and to #11 — #11 is the complaint that every
reference label derives from one unreviewed file, and this is the first thing here
that could falsify such a file rather than echo it.
"""
from __future__ import annotations

import importlib
import itertools
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import tomllib  # noqa: E402

from coprime.providers.base import PROVIDERS  # noqa: E402

PROVIDERS_DIR = ROOT / "coprime" / "providers"
PROVIDERS_TOML = ROOT / "ops" / "providers.toml"
FLAGS_TOML = ROOT / "flags.toml"

# Runtime names an allowlist in this repo can be written against. The pool is what
# makes B^-1 enumerable: a declaration is a subset of it, and subsets that import
# nothing are observationally indistinguishable from each other.
RUNTIME_POOL = (
    "agnes_runtime",
    "transformers_plugin",
    "vllm",
    "local",
    "minicpm_v",
    "firecrawl",
)

# Attempts are discrete and the router's attempt counter separates them, so they
# carry no tolerance. Deadlines do, because what we observe is a bound.
ATTEMPT_POOL = (1, 2, 3)
DEFAULT_TAU_MS = 250  # [defaults] deadline_ms in ops/providers.toml
TAUS = (0, 50, 250, 1000, 5000)


def _load(path: pathlib.Path) -> dict:
    with path.open("rb") as handle:
        return tomllib.load(handle)


def _registered() -> dict[str, str]:
    """module -> registered name, from the registry itself rather than from a
    second hand-written map. `minicpm` registers `minicpm-o`; a map here would be
    the thing needing review, and #11 is about files needing review."""
    out: dict[str, str] = {}
    for name in PROVIDERS.names():
        entry = PROVIDERS.resolve(name)
        module = getattr(entry, "__module__", "").rsplit(".", 1)[-1]
        if module and module not in {"base", "_template"}:
            out[module] = name
    return out


def _declared(module) -> dict:
    """What the module says at module scope. Absent keys say nothing, which is a
    fact and not an error."""
    runtimes = getattr(module, "_RUNTIMES", None)
    modalities = getattr(module, "OMNI_MODALITIES", None)
    return {
        "attempts": getattr(module, "MAX_ATTEMPTS", None),
        "deadline_ms": getattr(module, "DEADLINE_MS", None),
        "runtimes": tuple(n for n, _ in runtimes) if runtimes else (),
        "modalities": len(modalities) if modalities else None,
    }


def _observed(module, table: dict | None, flags: dict) -> dict:
    """What the registry and the interpreter can see, without a running endpoint.

    A declared runtime we cannot import contributes `False` here whatever the
    module claims. That is the equivalence that makes B non-injective.
    """
    importable = False
    declared = getattr(module, "_RUNTIMES", None)
    if declared:
        for module_name, _ in declared:
            try:
                importlib.import_module(module_name)
                importable = True
            except Exception:  # noqa: BLE001 — absent runtime *is* the observation
                continue
    flag = getattr(module, "FLAG", None)
    return {
        "table": table is not None,
        "owner": (table or {}).get("owner"),
        "gate": _mentions(flags, flag) if flag else None,
        "deadline_ms": (table or {}).get("deadline_ms"),
        "attempts": ((table or {}).get("retries") or 0) + 1,
        "runtimes_importable": importable if declared else None,
    }


def _mentions(node, flag: str) -> bool:
    if isinstance(node, dict):
        return flag in node or any(_mentions(v, flag) for v in node.values())
    if isinstance(node, list):
        return flag in node or any(_mentions(v, flag) for v in node)
    return node == flag


def _deadline_pool(observed: dict, tau: int) -> list[int]:
    """The distinguishable latency claims at tolerance tau: the bound itself and
    the two edges of the window. Deduped, because tau=0 has one of them."""
    bound = observed["deadline_ms"]
    if bound is None:
        return [DEFAULT_TAU_MS]
    pool = [bound, max(0, bound - tau), bound + tau]
    return list(dict.fromkeys(pool))


def _admissible(declared: dict, observed: dict, tau: int) -> list[tuple]:
    """B^-1(observed) at latency tolerance tau.

    Enumerated rather than solved: the space is small and the enumeration is
    readable. Every (deadline, attempts, runtime-subset) triple that reproduces the
    observation. Subsets the observation cannot separate are all counted, which is
    the point — the count *is* the identifiability loss.
    """
    out = []
    for deadline in _deadline_pool(observed, tau):
        for attempts in ATTEMPT_POOL:
            if attempts != observed["attempts"]:
                continue
            for size in range(len(RUNTIME_POOL) + 1):
                for combo in itertools.combinations(RUNTIME_POOL, size):
                    if _reproduces(combo, observed, declared):
                        out.append((deadline, attempts, combo))
    return out


def _reproduces(combo: tuple, observed: dict, declared: dict) -> bool:
    """Three equivalence classes, and only three.

    * a declared runtime that imports is visible;
    * a declared runtime that does not import is invisible, so it collapses into
      silence — which is the class every Agnes and MiniCPM tier currently sits in;
    * an undeclared runtime is invisible too, hence the collapse.
    """
    if observed["runtimes_importable"] is None:
        return not combo  # never declared a runtime: only silence matches
    if not combo:
        return observed["runtimes_importable"] is False
    hits = set(declared["runtimes"]) & set(combo)
    if hits:
        return observed["runtimes_importable"] is True
    return observed["runtimes_importable"] is False


def _rows(tau: int) -> list[dict]:
    cfg = _load(PROVIDERS_TOML)
    tables = cfg["providers"]
    flags = _load(FLAGS_TOML)
    rows = []
    for module_name, name in sorted(_registered().items()):
        module = importlib.import_module(f"coprime.providers.{module_name}")
        declared = _declared(module)
        table = tables.get(name)
        observed = _observed(module, table, flags)
        admissible = _admissible(declared, observed, tau)
        rows.append({
            "module": module_name,
            "name": name,
            "declared": {k: v for k, v in declared.items() if v not in (None, ())},
            "observed": observed,
            "admissible": len(admissible),
            "identifiability": round(1.0 / len(admissible), 4) if admissible else 0.0,
        })
    return rows


def risk_cover(tau: int, rows: list[dict]) -> float:
    """Mean share of the behaviour-equivalent declaration space each declaration
    pins: mean(1 / |B^-1|). Monotone decreasing in tau by construction — widening
    the tolerance admits more declarations for the same behaviour."""
    fresh = {row["module"]: row for row in _rows(tau)}
    total = 0.0
    for row in rows:
        total += fresh[row["module"]]["identifiability"]
    return round(total / len(rows), 4) if rows else 0.0


def _print_table(rows: list[dict], taus: tuple[int, ...]) -> None:
    print(f"{'module':<14} {'name':<15} {'|B^-1|':>7} {'ident.':>8}  observed")
    print("-" * 92)
    for row in rows:
        o = row["observed"]
        print(
            f"{row['module']:<14} {row['name']:<15} {row['admissible']:>7} "
            f"{row['identifiability']:>8.4f}  table={o['table']} owner={o['owner']!r} "
            f"gate={o['gate']} deadline_ms={o['deadline_ms']} attempts={o['attempts']} "
            f"runtimes_importable={o['runtimes_importable']}"
        )
    print()
    print("risk_cover(tau) = mean(1 / |B^-1(observed)|). 1.0 everywhere would mean behaviour")
    print("pins every declaration. It does not, and the allowlists are why. Three")
    print("distinguishable latency claims survive in any window, so it saturates:")
    for tau in taus:
        print(f"  tau={tau:<6} {risk_cover(tau, rows):.4f}")


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    taus = TAUS
    for arg in argv:
        if arg.startswith("--tau"):
            value = arg.split("=", 1)[1] if "=" in arg else argv[argv.index(arg) + 1]
            taus = (int(value),)
    rows = _rows(taus[0] if taus else DEFAULT_TAU_MS)
    if as_json:
        print(json.dumps(
            {"taus": taus, "rows": rows, "risk_cover": {str(t): risk_cover(t, rows) for t in taus}},
            indent=2, default=str,
        ))
    else:
        _print_table(rows, taus)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
