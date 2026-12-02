import json
from pathlib import Path
from typing import Any, Dict, List
from src.orchestrator import MultiAgentOrchestrator

CASES_PATH = Path(__file__).resolve().parent / "cases" / "synthetic_cases.json"
RESULTS_PATH = Path(__file__).resolve().parent / "cases" / "ablation_results.json"

ABLATION_CONFIGS: List[Dict[str, Any]] = [
    {
        "id": "full",
        "label": "Sistema Completo (4 Agentes)",
        "removed": "Nenhum",
        "enabled_agents": ["rules", "bayesian", "llm", "neuro_symbolic"],
    },
    {
        "id": "without_rules",
        "label": "Sem Agente de Regras (-Regras)",
        "removed": "Regras",
        "enabled_agents": ["bayesian", "llm", "neuro_symbolic"],
    },
    {
        "id": "without_bayesian",
        "label": "Sem Rede Bayesiana (-BN)",
        "removed": "Rede Bayesiana",
        "enabled_agents": ["rules", "llm", "neuro_symbolic"],
    },
    {
        "id": "without_llm",
        "label": "Sem Agente LLM (-LLM)",
        "removed": "LLM",
        "enabled_agents": ["rules", "bayesian", "neuro_symbolic"],
    },
    {
        "id": "without_neuro_symbolic",
        "label": "Sem Agente Neuro-Simbólico (-NS)",
        "removed": "Neuro-Simbólico",
        "enabled_agents": ["rules", "bayesian", "llm"],
    },
    {
        "id": "only_rules",
        "label": "Baseline: Apenas Regras",
        "removed": "BN, LLM, NS",
        "enabled_agents": ["rules"],
    },
    {
        "id": "only_bayesian",
        "label": "Baseline: Apenas Rede Bayesiana",
        "removed": "Regras, LLM, NS",
        "enabled_agents": ["bayesian"],
    },
    {
        "id": "only_llm",
        "label": "Baseline: Apenas LLM",
        "removed": "Regras, BN, NS",
        "enabled_agents": ["llm"],
    },
    {
        "id": "only_neuro_symbolic",
        "label": "Baseline: Apenas Neuro-Simbólico",
        "removed": "Regras, BN, LLM",
        "enabled_agents": ["neuro_symbolic"],
    },
]

CATEGORIES = ("facil", "ambiguo", "dados_faltantes", "conflito")


def run_ablation_study(use_live_llm: bool = False) -> Dict[str, Any]:
    cases_payload = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    cases = cases_payload["cases"]
    orchestrator = MultiAgentOrchestrator()

    summary_rows: List[Dict[str, Any]] = []

    for config in ABLATION_CONFIGS:
        correct_total = 0
        conflicts_detected = 0
        category_hits: Dict[str, List[bool]] = {cat: [] for cat in CATEGORIES}
        failed_cases: List[Dict[str, str]] = []

        for case in cases:
            outcome = orchestrator.run_case(
                case=case,
                enabled_agents=config["enabled_agents"],
                use_live_llm=use_live_llm,
            )
            is_correct = bool(outcome["matches_expected"])
            if is_correct:
                correct_total += 1
            else:
                failed_cases.append({
                    "case_id": case["id"],
                    "category": case["category"],
                    "expected": case["expected_decision"],
                    "got": outcome["final_decision"],
                })

            if outcome["conflict"]["has_conflict"]:
                conflicts_detected += 1

            cat = case["category"]
            if cat in category_hits:
                category_hits[cat].append(is_correct)

        category_accuracy = {
            cat: round((sum(vals) / len(vals)) * 100, 1) if vals else 0.0
            for cat, vals in category_hits.items()
        }

        summary_rows.append({
            "id": config["id"],
            "label": config["label"],
            "removed": config["removed"],
            "enabled_agents": config["enabled_agents"],
            "correct": correct_total,
            "total": len(cases),
            "accuracy_pct": round((correct_total / len(cases)) * 100, 1),
            "conflicts_detected": conflicts_detected,
            "category_accuracy": category_accuracy,
            "failed_cases": failed_cases,
        })

    return {
        "total_cases": len(cases),
        "use_live_llm": use_live_llm,
        "configs": summary_rows,
    }


def format_markdown_table(report: Dict[str, Any]) -> str:
    lines = [
        "| Configuração | Acertos | Acurácia Geral | Fácil | Ambíguo | Dados Faltantes | Conflito | Conflitos Detectados |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for row in report["configs"]:
        ca = row["category_accuracy"]
        lines.append(
            f"| {row['label']} | {row['correct']}/{row['total']} | **{row['accuracy_pct']}%** "
            f"| {ca['facil']}% | {ca['ambiguo']}% | {ca['dados_faltantes']}% | {ca['conflito']}% "
            f"| {row['conflicts_detected']} |"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    import sys

    live_mode = "--live" in sys.argv
    result = run_ablation_study(use_live_llm=live_mode)
    RESULTS_PATH.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    mode_label = "LLM REAL" if live_mode else "OFFLINE REPRODUTÍVEL"
    print(f"\n=== ESTUDO DE ABLAÇÃO ({mode_label}) — TRIAGEM CLÍNICA MULTIAGENTE ===\n")
    print(format_markdown_table(result))
    print(f"\nResultado completo salvo em: {RESULTS_PATH}")
