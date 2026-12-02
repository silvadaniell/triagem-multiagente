from typing import Any, Dict, List, Set, Tuple
from src.models import AgentResult


class RuleAgent:
    """
    Agente 1 — Motor Simbólico baseado em Regras (Forward-Chaining).
    Opera estritamente sobre fatos estruturados e explica sua decisão pelo rastro
    de regras intermediárias e finais disparadas.
    """

    AGENT_ID = "rules"
    AGENT_NAME = "Agente de Regras"
    PARADIGM = "Simbólico (Motor de Regras Forward-Chaining)"

    CRITICAL_FIELDS = (
        "spo2",
        "pas",
        "fc",
        "temperatura",
        "dor_toracica",
        "dispneia",
        "rigidez_nuca",
        "alteracao_consciencia",
        "sangramento_ativo",
        "dor_intensa",
    )

    @staticmethod
    def _num(facts: Dict[str, Any], key: str):
        val = facts.get(key)
        if val is None or val == "":
            return None
        try:
            return float(val)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _bool(facts: Dict[str, Any], key: str) -> bool:
        return bool(facts.get(key) is True)

    def evaluate_facts(self, facts: Dict[str, Any]) -> Tuple[str, float, List[Dict[str, str]], Set[str], bool]:
        """
        Executa encadeamento para frente (forward-chaining) em duas camadas:
        Camada 1: deriva síndromes/alertas clínicos intermediários.
        Camada 2: infere a classificação final do Protocolo de Manchester.
        """
        derived_facts: Set[str] = set()
        rule_trace: List[Dict[str, str]] = []

        spo2 = self._num(facts, "spo2")
        pas = self._num(facts, "pas")
        fc = self._num(facts, "fc")
        temp = self._num(facts, "temperatura")

        dor_toracica = self._bool(facts, "dor_toracica")
        irradiacao = self._bool(facts, "irradiacao")
        sudorese = self._bool(facts, "sudorese")
        dispneia = self._bool(facts, "dispneia")
        rigidez_nuca = self._bool(facts, "rigidez_nuca")
        alt_consciencia = self._bool(facts, "alteracao_consciencia")
        sangramento = self._bool(facts, "sangramento_ativo")
        dor_intensa = self._bool(facts, "dor_intensa")

        observed_count = sum(
            1 for key in self.CRITICAL_FIELDS if facts.get(key) is not None and facts.get(key) != ""
        )

        # --- Camada 1: Regras de derivação de síndromes e sinais de alarme ---
        if spo2 is not None and spo2 < 90:
            derived_facts.add("hipoxemia_grave")
            rule_trace.append({
                "rule_id": "R01",
                "condition": f"SpO2 ({spo2:.0f}%) < 90%",
                "derived": "hipoxemia_grave",
                "protocol": "MAN-01",
            })

        if pas is not None and pas < 90:
            derived_facts.add("choque_hemodinamico")
            rule_trace.append({
                "rule_id": "R02",
                "condition": f"PAS ({pas:.0f} mmHg) < 90 mmHg",
                "derived": "choque_hemodinamico",
                "protocol": "MAN-02",
            })

        if alt_consciencia:
            derived_facts.add("rebaixamento_neurologico")
            rule_trace.append({
                "rule_id": "R03",
                "condition": "alteracao_consciencia == True",
                "derived": "rebaixamento_neurologico",
                "protocol": "MAN-02",
            })

        if sangramento:
            derived_facts.add("hemorragia_ativa")
            rule_trace.append({
                "rule_id": "R04",
                "condition": "sangramento_ativo == True",
                "derived": "hemorragia_ativa",
                "protocol": "MAN-02",
            })

        if dor_toracica and (irradiacao or sudorese):
            derived_facts.add("sindrome_coronariana_aguda")
            triggers = ["dor_toracica"]
            if irradiacao:
                triggers.append("irradiacao")
            if sudorese:
                triggers.append("sudorese")
            rule_trace.append({
                "rule_id": "R05",
                "condition": " ∧ ".join(triggers),
                "derived": "sindrome_coronariana_aguda",
                "protocol": "MAN-03",
            })

        if temp is not None and temp >= 39.0 and rigidez_nuca:
            derived_facts.add("sindrome_meningea")
            rule_trace.append({
                "rule_id": "R06",
                "condition": f"temperatura ({temp:.1f}°C) >= 39.0°C ∧ rigidez_nuca",
                "derived": "sindrome_meningea",
                "protocol": "MAN-04",
            })

        if spo2 is not None and 90 <= spo2 <= 93:
            derived_facts.add("hipoxemia_leve")
            rule_trace.append({
                "rule_id": "R07",
                "condition": f"90% <= SpO2 ({spo2:.0f}%) <= 93%",
                "derived": "hipoxemia_leve",
                "protocol": "MAN-06",
            })

        if temp is not None and temp >= 38.5 and "sindrome_meningea" not in derived_facts:
            derived_facts.add("febre_alta")
            rule_trace.append({
                "rule_id": "R08",
                "condition": f"temperatura ({temp:.1f}°C) >= 38.5°C",
                "derived": "febre_alta",
                "protocol": "MAN-06",
            })

        if fc is not None and fc > 110:
            derived_facts.add("taquicardia")
            rule_trace.append({
                "rule_id": "R09",
                "condition": f"FC ({fc:.0f} bpm) > 110 bpm",
                "derived": "taquicardia",
                "protocol": "MAN-06",
            })

        if (dor_intensa or dispneia or dor_toracica) and not (
            {"sindrome_coronariana_aguda", "sindrome_meningea"} & derived_facts
        ):
            derived_facts.add("sintoma_moderado_alerta")
            active = [
                name
                for name, flag in (
                    ("dor_intensa", dor_intensa),
                    ("dispneia", dispneia),
                    ("dor_toracica", dor_toracica),
                )
                if flag
            ]
            rule_trace.append({
                "rule_id": "R10",
                "condition": " ∨ ".join(active),
                "derived": "sintoma_moderado_alerta",
                "protocol": "MAN-06",
            })

        # --- Camada 2: Inferência da Prioridade Final ---
        insufficient_data = observed_count == 0

        if {"hipoxemia_grave", "choque_hemodinamico", "rebaixamento_neurologico", "hemorragia_ativa"} & derived_facts:
            decision = "EMERGENCIA"
            confidence = 0.97
            rule_trace.append({
                "rule_id": "R11",
                "condition": " ∨ ".join(
                    sorted(
                        {"hipoxemia_grave", "choque_hemodinamico", "rebaixamento_neurologico", "hemorragia_ativa"}
                        & derived_facts
                    )
                ),
                "derived": "PRIORIDADE = EMERGENCIA",
                "protocol": "MAN-01/MAN-02",
            })
        elif {"sindrome_coronariana_aguda", "sindrome_meningea"} & derived_facts:
            decision = "MUITO_URGENTE"
            confidence = 0.94
            rule_trace.append({
                "rule_id": "R12",
                "condition": " ∨ ".join(
                    sorted({"sindrome_coronariana_aguda", "sindrome_meningea"} & derived_facts)
                ),
                "derived": "PRIORIDADE = MUITO_URGENTE",
                "protocol": "MAN-03/MAN-04",
            })
        elif {"hipoxemia_leve", "febre_alta", "taquicardia", "sintoma_moderado_alerta"} & derived_facts:
            decision = "URGENTE"
            confidence = 0.86
            rule_trace.append({
                "rule_id": "R13",
                "condition": " ∨ ".join(
                    sorted(
                        {"hipoxemia_leve", "febre_alta", "taquicardia", "sintoma_moderado_alerta"}
                        & derived_facts
                    )
                ),
                "derived": "PRIORIDADE = URGENTE",
                "protocol": "MAN-06",
            })
        elif insufficient_data:
            decision = "POUCO_URGENTE"
            confidence = 0.25
            rule_trace.append({
                "rule_id": "R15",
                "condition": "Nenhum campo clínico estruturado preenchido (regras não leem texto livre)",
                "derived": "FALLBACK = POUCO_URGENTE (baixa confiança)",
                "protocol": "MAN-07",
            })
        else:
            decision = "POUCO_URGENTE"
            confidence = 0.88 if observed_count >= 5 else 0.65
            rule_trace.append({
                "rule_id": "R14",
                "condition": f"{observed_count} campos estruturados observados sem sinal de alarme",
                "derived": "PRIORIDADE = POUCO_URGENTE",
                "protocol": "MAN-07",
            })

        return decision, confidence, rule_trace, derived_facts, insufficient_data

    def run(self, case: Dict[str, Any]) -> AgentResult:
        facts = case.get("structured_data") or {}
        decision, confidence, rule_trace, derived_facts, insufficient = self.evaluate_facts(facts)

        fired_ids = [item["rule_id"] for item in rule_trace]
        if insufficient:
            explanation = (
                "Os campos estruturados de sinais vitais e sintomas vieram vazios; "
                "o motor de regras simbólico puro não processa relato em linguagem natural "
                f"(disparou {fired_ids[-1]} com confiança reduzida)."
            )
        else:
            summary_steps = " → ".join(f"{r['rule_id']}({r['derived']})" for r in rule_trace)
            explanation = f"Rastro de regras disparadas: {summary_steps}."

        return AgentResult(
            agent_id=self.AGENT_ID,
            agent_name=self.AGENT_NAME,
            paradigm=self.PARADIGM,
            decision=decision,
            confidence=confidence,
            explanation=explanation,
            details={
                "rule_trace": rule_trace,
                "derived_facts": sorted(derived_facts),
                "insufficient_structured_data": insufficient,
                "fired_rule_ids": fired_ids,
            },
        )
