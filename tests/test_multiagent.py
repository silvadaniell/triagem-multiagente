import json
import unittest
from pathlib import Path
from src.agents.rule_agent import RuleAgent
from src.agents.bayesian_agent import BayesianAgent
from src.agents.neuro_symbolic_agent import NeuroSymbolicAgent
from src.orchestrator import MultiAgentOrchestrator
from run_ablation import run_ablation_study

CASES_PATH = Path(__file__).resolve().parents[1] / "cases" / "synthetic_cases.json"


class TestMultiAgentTriage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))["cases"]
        cls.orchestrator = MultiAgentOrchestrator()

    def test_minimum_10_cases_and_required_categories(self):
        self.assertGreaterEqual(len(self.cases), 10)
        categories = {c["category"] for c in self.cases}
        self.assertTrue({"facil", "ambiguo", "dados_faltantes", "conflito"}.issubset(categories))
        conflict_cases = [c for c in self.cases if c.get("expected_conflict")]
        self.assertGreaterEqual(len(conflict_cases), 2)

    def test_bayesian_posteriors_sum_to_one_with_missing_data(self):
        bn = BayesianAgent()
        res = bn.run({
            "structured_data": {
                "idade": 76,
                "comorbidade": True,
                "spo2": None,
                "pas": None,
                "dispneia": True,
            }
        })
        total = sum(res.details["posteriors"].values())
        self.assertAlmostEqual(total, 1.0, places=2)
        self.assertIn("SinaisVitais", res.details["marginalized_variables"])
        self.assertEqual(res.decision, "MUITO_URGENTE")

    def test_neuro_symbolic_handles_negation_and_text_extraction(self):
        ns = NeuroSymbolicAgent()
        case_neg = next(c for c in self.cases if c["id"] == "TRI-06")
        res = ns.run(case_neg, use_live_llm=False)
        self.assertEqual(res.decision, "URGENTE")
        self.assertTrue(len(res.details["negated_terms"]) >= 2)

        case_hidden_pas = next(c for c in self.cases if c["id"] == "TRI-12")
        res_pas = ns.run(case_hidden_pas, use_live_llm=False)
        self.assertEqual(res_pas.decision, "EMERGENCIA")
        self.assertEqual(res_pas.details["extracted_from_text"].get("pas"), 84.0)

    def test_conflict_cases_detected_and_resolved_correctly(self):
        for case_id in ("TRI-10", "TRI-11", "TRI-12"):
            case = next(c for c in self.cases if c["id"] == case_id)
            outcome = self.orchestrator.run_case(case, use_live_llm=False)
            self.assertTrue(outcome["conflict"]["has_conflict"], f"{case_id} deveria gerar conflito")
            self.assertEqual(
                outcome["final_decision"],
                case["expected_decision"],
                f"Falha na resolução do conflito em {case_id}",
            )

    def test_full_system_and_ablation(self):
        ablation = run_ablation_study(use_live_llm=False)
        full = next(c for c in ablation["configs"] if c["id"] == "full")
        self.assertEqual(full["correct"], full["total"])
        only_rules = next(c for c in ablation["configs"] if c["id"] == "only_rules")
        self.assertLess(only_rules["accuracy_pct"], full["accuracy_pct"])


if __name__ == "__main__":
    unittest.main()
