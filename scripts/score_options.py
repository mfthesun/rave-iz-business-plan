#!/usr/bin/env python3
"""Reproducible weighted scoring of four project options.

Scores are explicit workshop judgments, not measured performance. Financial
scores use the existing adverse model results and must not be interpreted as
an investment recommendation.
"""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEIGHTS = ROOT / "data/assumptions/option_weights.csv"
SCORES = ROOT / "data/assumptions/option_scores.csv"
OUT = ROOT / "outputs/defense"


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def load_inputs(weights_path: Path = WEIGHTS, scores_path: Path = SCORES):
    weight_rows = read_rows(weights_path)
    weights = {row["criterion"]: float(row["weight"]) for row in weight_rows}
    if not weights or abs(sum(weights.values()) - 1.0) > 1e-9:
        raise ValueError("weights must be nonempty and sum to 1")
    scores: dict[str, dict[str, float]] = {}
    for row in read_rows(scores_path):
        criterion, option = row["criterion"], row["option"]
        score = float(row["score"])
        if criterion not in weights or not 1 <= score <= 5:
            raise ValueError("score must use a declared criterion and the 1–5 scale")
        scores.setdefault(option, {})[criterion] = score
    if not scores or any(set(values) != set(weights) for values in scores.values()):
        raise ValueError("every option must have exactly one score per criterion")
    return weights, scores


def weighted_scores(weights: dict[str, float], scores: dict[str, dict[str, float]]):
    return {
        option: sum(weights[criterion] * values[criterion] for criterion in weights)
        for option, values in scores.items()
    }


def perturb_weight(weights: dict[str, float], criterion: str, factor: float):
    if criterion not in weights or factor <= 0:
        raise ValueError("known criterion and positive factor required")
    target = weights[criterion] * factor
    remaining = 1.0 - target
    other_sum = 1.0 - weights[criterion]
    if remaining < 0 or other_sum <= 0:
        raise ValueError("perturbation outside the valid simplex")
    return {
        key: target if key == criterion else value / other_sum * remaining
        for key, value in weights.items()
    }


def ranked(totals: dict[str, float]) -> list[tuple[str, float]]:
    return sorted(totals.items(), key=lambda item: (-item[1], item[0]))


def main() -> None:
    weights, scores = load_inputs()
    OUT.mkdir(parents=True, exist_ok=True)
    totals = weighted_scores(weights, scores)
    order = [name for name, _ in ranked(totals)]
    with (OUT / "option_scoring.csv").open("w", encoding="utf-8", newline="") as handle:
        fields = ["criterion", "weight", *order]
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for criterion, weight in weights.items():
            writer.writerow({
                "criterion": criterion,
                "weight": f"{weight:.4f}",
                **{option: f"{scores[option][criterion]:.1f}" for option in order},
            })
        writer.writerow({
            "criterion": "Итоговый взвешенный балл",
            "weight": "1.0000",
            **{option: f"{totals[option]:.4f}" for option in order},
        })
        writer.writerow({
            "criterion": "Ранг",
            "weight": "",
            **{option: str(order.index(option) + 1) for option in order},
        })
    with (OUT / "option_sensitivity.csv").open("w", encoding="utf-8", newline="") as handle:
        fields = ["criterion", "perturbation", "leader", "leader_score", "second", "second_score", "ranking"]
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for criterion in weights:
            for factor in (0.9, 1.1):
                adjusted = weighted_scores(perturb_weight(weights, criterion, factor), scores)
                places = ranked(adjusted)
                writer.writerow({
                    "criterion": criterion,
                    "perturbation": f"x{factor:.1f}",
                    "leader": places[0][0],
                    "leader_score": f"{places[0][1]:.4f}",
                    "second": places[1][0],
                    "second_score": f"{places[1][1]:.4f}",
                    "ranking": " > ".join(name for name, _ in places),
                })
    for name, score in ranked(totals):
        print(f"{name}: {score:.2f}")


if __name__ == "__main__":
    main()
