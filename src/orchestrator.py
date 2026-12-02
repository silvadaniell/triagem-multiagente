from typing import Any, Dict, List, Optional
from src.models import AgentResult, PRIORITY_LABELS, PRIORITY_ORDER
from src.agents.rule_agent import RuleAgent
from src.agents.bayesian_agent import BayesianAgent
from src.agents.llm_agent import LLMAgent
from src.agents.neuro_symbolic_agent import NeuroSymbolicAgent

ALL_AGENT_IDS = ("rules", "bayesian", "llm", "neuro_symbolic")

AGENT_WEIGHTS: Dict[str, float] = {
    "neuro_symbolic": 1.35,
    "rules": 1.25,
    "bayesian": 1.10,
    "llm": 0.95,
}


class MultiAgentOrchestrator:
    """
    Orquestrador Multiagente de Triagem Clínica.
    Executa os agentes habilitados, detecta conflitos explícitos entre paradigmas
    e resolve discordâncias seguindo a política clínica de segurança (MAN-08).
    """

    def __init__(self):
        self.rule_agent = RuleAgent()
        self.bayesian_agent = BayesianAgent()
        self.llm_agent = LLMAgent()
        self.neuro_symbolic_agent = NeuroSymbolicAgent(rule_engine=self.rule_agent)

    def _run_enabled_agents(
        self,
        case: Dict[str, Any],
        enabled_agents: List[str],
        use_live_llm: bool = True,
    ) -> Dict[str, AgentResult]:
        results: Dict[str, AgentResult] = {}
        if "rules" in enabled_agents:
            results["rules"] = self.rule_agent.run(case)
        if "bayesian" in enabled_agents:
            results["bayesian"] = self.bayesian_agent.run(case)
        if "llm" in enabled_agents:
            results["llm"] = self.llm_agent.run(case, use_live_llm=use_live_llm)
        if "neuro_symbolic" in enabled_agents:
            results["neuro_symbolic"] = self.neuro_symbolic_agent.run(case, use_live_llm=use_live_llm)
        return results

    @staticmethod
    def _detect_conflicts(results: Dict[str, AgentResult]) -> Dict[str, Any]:
        unique_decisions = sorted(
            {res.decision for res in results.values()},
            key=lambda d: -PRIORITY_ORDER[d],
        )
        has_conflict = len(unique_decisions) > 1
        disagreements: List[Dict[str, str]] = []

        if has_conflict:
            items = list(results.values())
            for i in range(len(items)):
                for j in range(i + 1, len(items)):
                    if items[i].decision != items[j].decision:
                        disagreements.append({
                            "agent_a": items[i].agent_name,
                            "decision_a": items[i].decision,
                            "agent_b": items[j].agent_name,
                            "decision_b": items[j].decision,
                        })

        return {
            "has_conflict": has_conflict,
            "unique_decisions": unique_decisions,
            "disagreements": disagreements,
        }

    @staticmethod
    def _count_missing_vitals(case: Dict[str, Any]) -> int:
        structured = case.get("structured_data") or {}
        return sum(1 for k in ("spo2", "pas", "fc", "temperatura") if structured.get(k) is None)

    def _resolve_decision(
        self,
        case: Dict[str, Any],
        results: Dict[str, AgentResult],
        has_conflict: bool,
    ) -> Dict[str, Any]:
        if not results:
            return {
                "final_decision": "POUCO_URGENTE",
                "policy_id": "POL-EMPTY",
                "policy_name": "Nenhum agente ativo",
                "resolution_rationale": "Nenhum agente foi habilitado para esta execução.",
            }

        if not has_conflict:
            decision = next(iter(results.values())).decision
            return {
                "final_decision": decision,
                "policy_id": "POL-CONSENSO",
                "policy_name": "Consenso Unânime entre os Agentes",
                "resolution_rationale": (
                    f"Todos os {len(results)} agentes ativos convergiram para {decision} "
                    "sem discordâncias."
                ),
            }

        rules_res = results.get("rules")
        bn_res = results.get("bayesian")
        ns_res = results.get("neuro_symbolic")
        missing_vitals = self._count_missing_vitals(case)

        # POL-01: Segurança Vital Simbólica (EMERGENCIA provada simbolicamente sempre vence)
        for critical_agent in (rules_res, ns_res):
            if critical_agent and critical_agent.decision == "EMERGENCIA":
                return {
                    "final_decision": "EMERGENCIA",
                    "policy_id": "POL-01",
                    "policy_name": "Segurança Vital — Precedência Simbólica Crítica (MAN-08)",
                    "resolution_rationale": (
                        f"{critical_agent.agent_name} provou simbolicamente condição de EMERGENCIA "
                        "(limiar vital ou síndrome crítica). Pelo princípio clínico da não-subtriagem (MAN-08), "
                        "a prova simbólica de emergência prevalece sobre divergências de outros agentes."
                    ),
                }

        # POL-02: Resgate Neuro-Simbólico em relato livre / campos estruturados vazios ou negações
        if ns_res:
            extracted = ns_res.details.get("extracted_from_text") or {}
            negated = ns_res.details.get("negated_terms") or []
            rules_blind = rules_res is not None and rules_res.details.get("insufficient_structured_data")
            if rules_blind and extracted and ns_res.decision in ("MUITO_URGENTE", "URGENTE"):
                return {
                    "final_decision": ns_res.decision,
                    "policy_id": "POL-02",
                    "policy_name": "Resgate Neuro-Simbólico de Relato Não-Estruturado",
                    "resolution_rationale": (
                        "Os campos estruturados estavam vazios (cegando o Agente de Regras puro), "
                        f"mas o Agente Neuro-Simbólico extraiu fatos clínicos do texto livre ({', '.join(extracted.keys())}) "
                        f"e inferiu simbolicamente {ns_res.decision}."
                    ),
                }
            if negated and ns_res.decision == "URGENTE" and (
                "llm" in results and results["llm"].decision == "MUITO_URGENTE"
            ):
                return {
                    "final_decision": ns_res.decision,
                    "policy_id": "POL-02B",
                    "policy_name": "Desambiguação Simbólica de Negações no Relato",
                    "resolution_rationale": (
                        f"O Agente Neuro-Simbólico identificou negações explícitas ({', '.join(negated)}) "
                        "no relato e validou simbolicamente que não há síndrome de alarme superior, "
                        "corrigindo a superestimação textual do LLM para URGENTE."
                    ),
                }

        # POL-03: Calibração Probabilística sob Dados Faltantes (Rede Bayesiana)
        if bn_res and missing_vitals >= 2:
            bn_prio = bn_res.decision
            bn_posteriors = bn_res.details.get("posteriors") or {}
            high_risk_prob = float(bn_posteriors.get("MUITO_URGENTE", 0.0)) + float(
                bn_posteriors.get("EMERGENCIA", 0.0)
            )
            highest_symbolic = max(
                (PRIORITY_ORDER[a.decision] for a in (rules_res, ns_res) if a is not None),
                default=1,
            )
            if PRIORITY_ORDER[bn_prio] > highest_symbolic and high_risk_prob >= 0.65:
                return {
                    "final_decision": bn_prio,
                    "policy_id": "POL-03",
                    "policy_name": "Calibração Probabilística sob Dados Faltantes (MAN-05 / MAN-08)",
                    "resolution_rationale": (
                        f"Há {missing_vitals} sinais vitais ausentes, limitando regras determinísticas. "
                        f"A Rede Bayesiana marginalizou as variáveis faltantes e calculou "
                        f"P(Alto Risco = MUITO_URGENTE ∨ EMERGENCIA) = {high_risk_prob * 100:.1f}% "
                        f"(com moda em {bn_prio} = {bn_res.confidence * 100:.1f}%), elevando a prioridade por segurança clínica."
                    ),
                }

        # POL-04: Consenso Ponderado com Desempate Conservador
        scores: Dict[str, float] = {}
        for agent_id, res in results.items():
            weight = AGENT_WEIGHTS.get(agent_id, 1.0)
            scores[res.decision] = scores.get(res.decision, 0.0) + (weight * res.confidence)

        best_decision = max(
            scores.items(),
            key=lambda item: (round(item[1], 4), PRIORITY_ORDER[item[0]]),
        )[0]

        return {
            "final_decision": best_decision,
            "policy_id": "POL-04",
            "policy_name": "Consenso Ponderado Conservador (MAN-08)",
            "resolution_rationale": (
                f"Conflito resolvido por votação ponderada pela confiança e especialidade dos agentes "
                f"ativos (pontuação: {', '.join(f'{k}={v:.2f}' for k, v in scores.items())}), "
                f"resultando em {best_decision}."
            ),
        }

    def run_case(
        self,
        case: Dict[str, Any],
        enabled_agents: Optional[List[str]] = None,
        use_live_llm: bool = True,
    ) -> Dict[str, Any]:
        active = [a for a in (enabled_agents or list(ALL_AGENT_IDS)) if a in ALL_AGENT_IDS]
        agent_results = self._run_enabled_agents(case, active, use_live_llm=use_live_llm)
        conflict_info = self._detect_conflicts(agent_results)
        resolution = self._resolve_decision(case, agent_results, conflict_info["has_conflict"])

        expected = case.get("expected_decision")
        matches_expected = (resolution["final_decision"] == expected) if expected else None

        return {
            "case_id": case.get("id", "CUSTOM"),
            "title": case.get("title", "Caso Customizado"),
            "category": case.get("category", "custom"),
            "enabled_agents": active,
            "final_decision": resolution["final_decision"],
            "final_decision_label": PRIORITY_LABELS[resolution["final_decision"]],
            "expected_decision": expected,
            "matches_expected": matches_expected,
            "conflict": conflict_info,
            "resolution": resolution,
            "agents": {k: v.to_dict() for k, v in agent_results.items()},
        }
