from litspark.core.models import Idea, IdeaCritique
from litspark.services.tournament import run_idea_tournament_heuristic


def test_run_idea_tournament_heuristic_ranks_best_supported_idea_first():
    ideas = [
        Idea(
            idea_id="idea-a",
            title="Idea A",
            hypothesis="Hypothesis A",
            novelty_reason="Novelty A",
            risks=["risk-1", "risk-2"],
            supporting_evidence_ids=["ev-1"],
            experiment_sketch="Experiment A",
            critique=IdeaCritique(score=7.0, strengths=[], weaknesses=[], revision_note=""),
        ),
        Idea(
            idea_id="idea-b",
            title="Idea B",
            hypothesis="Hypothesis B",
            novelty_reason="Novelty B",
            risks=["risk-1"],
            supporting_evidence_ids=["ev-1", "ev-2", "ev-3"],
            experiment_sketch="Experiment B",
            critique=IdeaCritique(score=8.2, strengths=[], weaknesses=[], revision_note=""),
        ),
    ]

    tournament = run_idea_tournament_heuristic(ideas)

    assert tournament.winner_idea_id == "idea-b"
    assert tournament.rankings[0].idea_id == "idea-b"
    assert tournament.rankings[0].rank == 1
    assert "pairwise" in tournament.summary.lower()
