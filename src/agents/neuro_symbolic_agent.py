import json
import os
import re
import urllib.request
from typing import Any, Dict, List, Optional, Tuple
from dotenv import load_dotenv
from src.models import AgentResult
from src.agents.rule_agent import RuleAgent

load_dotenv()


class NeuroSymbolicAgent:
    """
    Agente 4 — Agente Neuro-Simbólico (Combinação real dos dois mundos).

    Etapa 1 (Neural / Extração Estruturada):
      Extrai fatos clínicos estruturados (sintomas, negações explícitas e sinais vitais
      mencionados em texto livre) a partir do relato em linguagem natural do paciente.
    Etapa 2 (Simbólica / Validação e Inferência Encadeada):
      Mescla os fatos extraídos com dados estruturados aferidos, verifica contradições
      entre texto e oximetria/sinais vitais e executa o motor de regras forward-chaining
      (RuleAgent.evaluate_facts) para inferir síndromes e a prioridade final com prova formal.
    """

    AGENT_ID = "neuro_symbolic"
    AGENT_NAME = "Agente Neuro-Simbólico"
    PARADIGM = "Híbrido Neuro-Simbólico (Extração Neural + Motor Simbólico)"

    NEGATION_PATTERNS = (
        r"sem\s+",
        r"nego\s+",
        r"nega\s+",
        r"não\s+(?:tem|teve|apresenta|sente|relata)\s+",
        r"ausência\s+de\s+",
    )

    SYMPTOM_LEXICON: Dict[str, Tuple[str, ...]] = {
        "dor_toracica": ("dor torácica", "dor no peito", "aperto no peito", "peso no peito"),
        "irradiacao": ("irradiando", "sobe pro braço", "braço esquerdo", "mandíbula"),
        "sudorese": ("sudorese", "suando frio", "suor frio"),
        "dispneia": ("falta de ar", "dispneia", "dificuldade para respirar"),
        "rigidez_nuca": ("rigidez de nuca", "rigidez na nuca", "pescoço está travado", "pescoço travado", "queixo no peito"),
        "alteracao_consciencia": ("confusão mental", "quase desmaiando", "desmaio", "síncope", "rebaixamento"),
        "sangramento_ativo": ("sangramento ativo", "hemorragia"),
        "dor_intensa": ("dor intensa", "dor no corpo intensa", "muita dor", "dor forte"),
    }

    def __init__(self, rule_engine: Optional[RuleAgent] = None):
        self.rule_engine = rule_engine or RuleAgent()
        self.provider = (os.getenv("LLM_PROVIDER") or "gemini").strip().lower()
        self.model = (os.getenv("LLM_MODEL") or "gemini-2.5-flash").strip()
        self.base_url = (os.getenv("LLM_BASE_URL") or "").strip().rstrip("/")

    def _get_api_key(self) -> Optional[str]:
        key = (os.getenv("LLM_API_KEY") or "").strip()
        if key:
            return key
        if self.provider == "gemini":
            return (os.getenv("GEMINI_API_KEY") or "").strip() or None
        return None

    def _extract_facts_via_llm(self, api_key: str, relato: str) -> Optional[Dict[str, Any]]:
        prompt = f"""Extraia APENAS fatos clínicos estruturados do relato abaixo. Respeite negações ("sem X", "nego X" => false).
Retorne somente JSON válido com os campos encontrados (use null se não mencionado):
{{
  "spo2": number|null,
  "pas": number|null,
  "fc": number|null,
  "temperatura": number|null,
  "dor_toracica": boolean|null,
  "irradiacao": boolean|null,
  "sudorese": boolean|null,
  "dispneia": boolean|null,
  "rigidez_nuca": boolean|null,
  "alteracao_consciencia": boolean|null,
  "sangramento_ativo": boolean|null,
  "dor_intensa": boolean|null,
  "negated_terms": string[]
}}

Relato: "{relato}" """
        try:
            if self.provider == "openai_compatible":
                base = self.base_url or "https://api.openai.com/v1"
                payload = json.dumps({
                    "model": self.model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.0,
                }).encode("utf-8")
                req = urllib.request.Request(
                    f"{base}/chat/completions",
                    data=payload,
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {api_key}",
                        "User-Agent": "TriagemIA/1.0",
                    },
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=25) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                    text = body["choices"][0]["message"]["content"]
            else:
                from google import genai
                from google.genai import types

                client = (
                    genai.Client(vertexai=True, api_key=api_key)
                    if api_key.startswith("AQ.")
                    else genai.Client(api_key=api_key)
                )
                response = client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=types.GenerateContentConfig(temperature=0.0),
                )
                text = response.text or ""

            match = re.search(r"\{.*\}", text, flags=re.DOTALL)
            if match:
                return json.loads(match.group(0))
        except Exception:
            return None
        return None

    def _is_negated(self, text: str, term: str) -> bool:
        for neg in self.NEGATION_PATTERNS:
            if re.search(neg + r"(?:[\wÀ-ÿ]+\s+){0,2}" + re.escape(term), text):
                return True
        return False

    def _extract_facts_nlp(self, relato: str) -> Tuple[Dict[str, Any], List[str]]:
        text = relato.lower()
        extracted: Dict[str, Any] = {}
        negated: List[str] = []

        # Extração de sintomas com verificação explícita de negação
        for fact_key, terms in self.SYMPTOM_LEXICON.items():
            matched_positive = False
            matched_negative = False
            for term in terms:
                if term in text:
                    if self._is_negated(text, term):
                        matched_negative = True
                        negated.append(f"¬{fact_key} ('{term}')")
                    else:
                        matched_positive = True
            if matched_positive:
                extracted[fact_key] = True
            elif matched_negative:
                extracted[fact_key] = False

        # Extração de valores numéricos mencionados no texto livre
        temp_match = re.search(r"(?:febre|temperatura)[^\d]{0,12}(\d{2}[.,]\d)", text)
        if temp_match:
            extracted["temperatura"] = float(temp_match.group(1).replace(",", "."))

        pas_match = re.search(r"press[ãa]o[^\d]{0,18}(\d{2,3})\s*(?:x|por|/)\s*(\d{2,3})", text)
        if pas_match:
            extracted["pas"] = float(pas_match.group(1))

        spo2_match = re.search(r"(?:spo2|satura[çc][ãa]o)[^\d]{0,12}(\d{2,3})\s*%?", text)
        if spo2_match:
            extracted["spo2"] = float(spo2_match.group(1))

        return extracted, negated

    def run(self, case: Dict[str, Any], use_live_llm: bool = True) -> AgentResult:
        relato = case.get("relato_clinico", "")
        structured = dict(case.get("structured_data") or {})

        api_key = self._get_api_key() if use_live_llm else None
        llm_extracted = self._extract_facts_via_llm(api_key, relato) if api_key else None
        nlp_extracted, negated_terms = self._extract_facts_nlp(relato)

        if llm_extracted:
            extraction_mode = "llm_structured_extraction"
            extracted_facts = {
                k: v for k, v in llm_extracted.items() if k != "negated_terms" and v is not None
            }
            if isinstance(llm_extracted.get("negated_terms"), list):
                negated_terms = [str(n) for n in llm_extracted["negated_terms"]]
        else:
            extraction_mode = "nlp_structured_extraction"
            extracted_facts = nlp_extracted

        # Mesclagem validada: sinais vitais aferidos no equipamento têm precedência sobre texto
        merged_facts = dict(structured)
        newly_inferred_from_text: Dict[str, Any] = {}
        for key, value in extracted_facts.items():
            if merged_facts.get(key) is None:
                merged_facts[key] = value
                newly_inferred_from_text[key] = value

        # Detecção simbólica de contradição entre narrativa minimizadora e sinais vitais críticos
        contradictions: List[str] = []
        lower_relato = relato.lower()
        if (
            merged_facts.get("spo2") is not None
            and float(merged_facts["spo2"]) < 90
            and any(p in lower_relato for p in ("não é nada grave", "cansacinho leve", "posso aguardar"))
        ):
            contradictions.append(
                f"Contradição detectada: relato minimiza sintomas, mas SpO2 aferida é {merged_facts['spo2']}% (< 90%)."
            )

        # Etapa 2: Motor Simbólico Forward-Chaining sobre a base de fatos mesclada
        decision, confidence, rule_trace, derived_facts, _ = self.rule_engine.evaluate_facts(merged_facts)

        extracted_summary = (
            ", ".join(f"{k}={v}" for k, v in newly_inferred_from_text.items())
            if newly_inferred_from_text
            else "nenhum fato novo além dos campos estruturados"
        )
        rules_summary = " → ".join(f"{r['rule_id']}({r['derived']})" for r in rule_trace)
        neg_summary = f" Negações respeitadas: {', '.join(negated_terms)}." if negated_terms else ""
        contra_summary = f" {' '.join(contradictions)}" if contradictions else ""

        explanation = (
            f"[Extração] {extracted_summary}.{neg_summary}{contra_summary} "
            f"[Inferência Simbólica] {rules_summary}."
        )

        return AgentResult(
            agent_id=self.AGENT_ID,
            agent_name=self.AGENT_NAME,
            paradigm=self.PARADIGM,
            decision=decision,
            confidence=round(min(confidence, 0.96), 3),
            explanation=explanation,
            details={
                "extraction_mode": extraction_mode,
                "extracted_from_text": newly_inferred_from_text,
                "negated_terms": negated_terms,
                "contradictions": contradictions,
                "merged_facts": {k: v for k, v in merged_facts.items() if v is not None},
                "symbolic_rule_trace": rule_trace,
                "derived_facts": sorted(derived_facts),
            },
        )
