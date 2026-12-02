import itertools
from typing import Any, Dict, List, Optional
from src.models import AgentResult


class BayesianAgent:
    """
    Agente 2 — Rede Bayesiana Exata (DAG de 6 variáveis + CPTs + inferência por enumeração).
    Lida nativamente com dados faltantes via marginalização das variáveis não observadas
    e explica a decisão pelas probabilidades posteriores P(Prioridade | evidências).
    """

    AGENT_ID = "bayesian"
    AGENT_NAME = "Agente Rede Bayesiana"
    PARADIGM = "Probabilístico (Rede Bayesiana com Inferência Exata)"

    DOMAINS: Dict[str, List[str]] = {
        "Idade": ["jovem", "adulto", "idoso"],
        "Comorbidade": ["nao", "sim"],
        "SinaisVitais": ["normal", "alterado", "critico"],
        "SintomaAlarme": ["leve", "moderado", "cardiopulmonar", "grave"],
        "RiscoClinico": ["baixo", "moderado", "alto", "critico"],
        "Prioridade": ["POUCO_URGENTE", "URGENTE", "MUITO_URGENTE", "EMERGENCIA"],
    }

    # Priors dos nós raiz
    P_IDADE = {"jovem": 0.35, "adulto": 0.40, "idoso": 0.25}
    P_COMORBIDADE = {"nao": 0.65, "sim": 0.35}

    # P(SinaisVitais | Idade, Comorbidade)
    @staticmethod
    def p_sinais_vitais(val: str, idade: str, comorb: str) -> float:
        table = {
            ("jovem", "nao"): {"normal": 0.80, "alterado": 0.16, "critico": 0.04},
            ("jovem", "sim"): {"normal": 0.62, "alterado": 0.28, "critico": 0.10},
            ("adulto", "nao"): {"normal": 0.72, "alterado": 0.22, "critico": 0.06},
            ("adulto", "sim"): {"normal": 0.45, "alterado": 0.38, "critico": 0.17},
            ("idoso", "nao"): {"normal": 0.50, "alterado": 0.35, "critico": 0.15},
            ("idoso", "sim"): {"normal": 0.22, "alterado": 0.48, "critico": 0.30},
        }
        return table[(idade, comorb)][val]

    # P(SintomaAlarme | Comorbidade)
    @staticmethod
    def p_sintoma_alarme(val: str, comorb: str) -> float:
        table = {
            "nao": {"leve": 0.52, "moderado": 0.26, "cardiopulmonar": 0.14, "grave": 0.08},
            "sim": {"leve": 0.25, "moderado": 0.25, "cardiopulmonar": 0.35, "grave": 0.15},
        }
        return table[comorb][val]

    # P(RiscoClinico | Idade, Comorbidade, SinaisVitais, SintomaAlarme)
    @staticmethod
    def p_risco_clinico(
        risco: str, idade: str, comorb: str, vitais: str, sintoma: str
    ) -> float:
        if vitais == "critico" or sintoma == "grave":
            dist = {"baixo": 0.01, "moderado": 0.04, "alto": 0.15, "critico": 0.80}
            return dist[risco]

        if sintoma == "cardiopulmonar":
            if idade == "idoso" and comorb == "sim":
                dist = {"baixo": 0.02, "moderado": 0.12, "alto": 0.72, "critico": 0.14}
            elif comorb == "sim" or vitais == "alterado":
                dist = {"baixo": 0.04, "moderado": 0.22, "alto": 0.64, "critico": 0.10}
            else:
                dist = {"baixo": 0.08, "moderado": 0.42, "alto": 0.44, "critico": 0.06}
            return dist[risco]

        if vitais == "alterado":
            if idade == "idoso" and comorb == "sim":
                dist = {"baixo": 0.05, "moderado": 0.35, "alto": 0.50, "critico": 0.10}
            else:
                dist = {"baixo": 0.10, "moderado": 0.68, "alto": 0.18, "critico": 0.04}
            return dist[risco]

        if sintoma == "moderado":
            dist = {"baixo": 0.22, "moderado": 0.62, "alto": 0.14, "critico": 0.02}
            return dist[risco]

        # vitais == normal e sintoma == leve
        if idade == "idoso" and comorb == "sim":
            dist = {"baixo": 0.52, "moderado": 0.36, "alto": 0.10, "critico": 0.02}
        else:
            dist = {"baixo": 0.84, "moderado": 0.13, "alto": 0.02, "critico": 0.01}
        return dist[risco]

    # P(Prioridade | RiscoClinico, SinaisVitais)
    @staticmethod
    def p_prioridade(prioridade: str, risco: str, vitais: str) -> float:
        if vitais == "critico" or risco == "critico":
            dist = {
                "POUCO_URGENTE": 0.01,
                "URGENTE": 0.04,
                "MUITO_URGENTE": 0.17,
                "EMERGENCIA": 0.78,
            }
            return dist[prioridade]

        if risco == "alto":
            dist = {
                "POUCO_URGENTE": 0.03,
                "URGENTE": 0.17,
                "MUITO_URGENTE": 0.72,
                "EMERGENCIA": 0.08,
            }
            return dist[prioridade]

        if risco == "moderado":
            dist = {
                "POUCO_URGENTE": 0.14,
                "URGENTE": 0.72,
                "MUITO_URGENTE": 0.12,
                "EMERGENCIA": 0.02,
            }
            return dist[prioridade]

        dist = {
            "POUCO_URGENTE": 0.85,
            "URGENTE": 0.12,
            "MUITO_URGENTE": 0.02,
            "EMERGENCIA": 0.01,
        }
        return dist[prioridade]

    def _joint_probability(self, assignment: Dict[str, str]) -> float:
        idade = assignment["Idade"]
        comorb = assignment["Comorbidade"]
        vitais = assignment["SinaisVitais"]
        sintoma = assignment["SintomaAlarme"]
        risco = assignment["RiscoClinico"]
        prio = assignment["Prioridade"]

        return (
            self.P_IDADE[idade]
            * self.P_COMORBIDADE[comorb]
            * self.p_sinais_vitais(vitais, idade, comorb)
            * self.p_sintoma_alarme(sintoma, comorb)
            * self.p_risco_clinico(risco, idade, comorb, vitais, sintoma)
            * self.p_prioridade(prio, risco, vitais)
        )

    def infer_posterior(self, query_var: str, evidence: Dict[str, str]) -> Dict[str, float]:
        """Inferência exata por enumeração completa marginalizando variáveis ocultas."""
        unnormalized: Dict[str, float] = {val: 0.0 for val in self.DOMAINS[query_var]}
        hidden_vars = [v for v in self.DOMAINS if v not in evidence and v != query_var]

        for query_val in self.DOMAINS[query_var]:
            total = 0.0
            for combo in itertools.product(*(self.DOMAINS[v] for v in hidden_vars)):
                assignment = dict(evidence)
                assignment[query_var] = query_val
                for var_name, val in zip(hidden_vars, combo):
                    assignment[var_name] = val
                total += self._joint_probability(assignment)
            unnormalized[query_val] = total

        norm = sum(unnormalized.values()) or 1.0
        return {k: round(v / norm, 4) for k, v in unnormalized.items()}

    @staticmethod
    def extract_evidence(structured: Dict[str, Any]) -> Dict[str, str]:
        evidence: Dict[str, str] = {}

        idade = structured.get("idade")
        if idade is not None:
            age_val = float(idade)
            if age_val >= 65:
                evidence["Idade"] = "idoso"
            elif age_val >= 40:
                evidence["Idade"] = "adulto"
            else:
                evidence["Idade"] = "jovem"

        if structured.get("comorbidade") is not None:
            evidence["Comorbidade"] = "sim" if structured["comorbidade"] else "nao"

        spo2 = structured.get("spo2")
        pas = structured.get("pas")
        fc = structured.get("fc")
        temp = structured.get("temperatura")

        any_vital = any(v is not None for v in (spo2, pas, fc, temp))
        if any_vital:
            if (spo2 is not None and float(spo2) < 90) or (pas is not None and float(pas) < 90):
                evidence["SinaisVitais"] = "critico"
            elif (
                (spo2 is not None and float(spo2) <= 93)
                or (temp is not None and float(temp) >= 38.5)
                or (fc is not None and float(fc) > 110)
            ):
                evidence["SinaisVitais"] = "alterado"
            elif spo2 is not None and pas is not None:
                evidence["SinaisVitais"] = "normal"
            # Se só FC/Temp normais mas SpO2 e PAS faltando, deixamos SinaisVitais não observado para marginalizar!

        symptom_keys = (
            "alteracao_consciencia",
            "sangramento_ativo",
            "dor_toracica",
            "dispneia",
            "rigidez_nuca",
            "dor_intensa",
            "sudorese",
        )
        if any(structured.get(k) is not None for k in symptom_keys):
            if structured.get("alteracao_consciencia") or structured.get("sangramento_ativo"):
                evidence["SintomaAlarme"] = "grave"
            elif structured.get("dor_toracica") or structured.get("dispneia") or structured.get("rigidez_nuca"):
                evidence["SintomaAlarme"] = "cardiopulmonar"
            elif structured.get("dor_intensa") or structured.get("sudorese"):
                evidence["SintomaAlarme"] = "moderado"
            else:
                evidence["SintomaAlarme"] = "leve"

        return evidence

    def run(self, case: Dict[str, Any]) -> AgentResult:
        structured = case.get("structured_data") or {}
        evidence = self.extract_evidence(structured)
        marginalized = [
            v for v in ("Idade", "Comorbidade", "SinaisVitais", "SintomaAlarme") if v not in evidence
        ]

        posteriors = self.infer_posterior("Prioridade", evidence)
        risk_posteriors = self.infer_posterior("RiscoClinico", evidence)

        decision = max(posteriors.items(), key=lambda item: item[1])[0]
        confidence = posteriors[decision]

        probs_text = ", ".join(
            f"P({k})={v * 100:.1f}%" for k, v in sorted(posteriors.items(), key=lambda x: -x[1])
        )
        marg_text = (
            f" Variáveis faltantes marginalizadas: {', '.join(marginalized)}."
            if marginalized
            else " Todas as variáveis de entrada observadas."
        )
        explanation = f"Inferência bayesiana exata: {probs_text}.{marg_text}"

        return AgentResult(
            agent_id=self.AGENT_ID,
            agent_name=self.AGENT_NAME,
            paradigm=self.PARADIGM,
            decision=decision,
            confidence=confidence,
            explanation=explanation,
            details={
                "posteriors": posteriors,
                "risk_posteriors": risk_posteriors,
                "observed_evidence": evidence,
                "marginalized_variables": marginalized,
                "dag_edges": [
                    "Idade → SinaisVitais",
                    "Comorbidade → SinaisVitais",
                    "Comorbidade → SintomaAlarme",
                    "(Idade, Comorbidade, SinaisVitais, SintomaAlarme) → RiscoClinico",
                    "(RiscoClinico, SinaisVitais) → Prioridade",
                ],
            },
        )
