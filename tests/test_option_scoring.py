from pathlib import Path

import pytest

from scripts.score_options import load_inputs, perturb_weight, ranked, weighted_scores


def test_option_scoring_is_complete_and_pilot_leads():
    weights, scores = load_inputs()
    assert len(weights) == 5
    assert len(scores) == 4
    totals = weighted_scores(weights, scores)
    assert ranked(totals)[0][0] == "Партнерский пилот"
    assert totals["Партнерский пилот"] == pytest.approx(3.9)
    assert totals["Без проекта"] == pytest.approx(3.4)


def test_weight_perturbation_preserves_simplex_and_leader():
    weights, scores = load_inputs()
    for criterion in weights:
        for factor in (0.9, 1.1):
            adjusted = perturb_weight(weights, criterion, factor)
            assert sum(adjusted.values()) == pytest.approx(1.0)
            assert all(0 < value < 1 for value in adjusted.values())
            assert ranked(weighted_scores(adjusted, scores))[0][0] == "Партнерский пилот"


def test_invalid_weight_total_is_rejected(tmp_path: Path):
    source = Path(__file__).resolve().parents[1] / "data/assumptions"
    bad = tmp_path / "weights.csv"
    text = (source / "option_weights.csv").read_text(encoding="utf-8")
    bad.write_text(text.replace("0.25,доля", "0.20,доля", 1), encoding="utf-8")
    with pytest.raises(ValueError, match="sum to 1"):
        load_inputs(bad, source / "option_scores.csv")
