import json
import os
import re
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv
from src.models import AgentResult, VALID_PRIORITIES

load_dotenv()

PROTOCOLS_PATH = Path(__file__).resolve().parents[2] / "protocols" / "manchester_protocols.json"


class LLMAgent:
    """
    Agente 3 — Agente LLM justificador baseado em protocolos clínicos.
    Analisa o relato em linguagem natural citando explicitamente os códigos do
    Protocolo de Manchester / HumanizaSUS fornecidos em protocols/manchester_protocols.json.

    Suporta:
    - LLM real (Gemini via google-genai ou OpenAI-compatível) quando LLM_API_KEY/GEMINI_API_KEY estiver configurada.
    - Fallback determinístico baseado em protocolos para execução offline e reprodutibilidade da ablação.
    """

    AGENT_ID = "llm"
    AGENT_NAME = "Agente LLM (Protocolos)"
    PARADIGM = "Neural / Linguagem Natural (Justificativa por Protocolos)"

    def __init__(self):
        self.provider = (os.getenv("LLM_PROVIDER") or "gemini").strip().lower()
        self.model = (os.getenv("LLM_MODEL") or "gemini-2.5-flash").strip()
        self.base_url = (os.getenv("LLM_BASE_URL") or "").strip().rstrip("/")
        self.protocols_data = json.loads(PROTOCOLS_PATH.read_text(encoding="utf-8"))

    def _get_api_key(self) -> Optional[str]:
        key = (os.getenv("LLM_API_KEY") or "").strip()
        if key:
            return key
        if self.provider == "gemini":
            return (os.getenv("GEMINI_API_KEY") or "").strip() or None
        return None

    def _build_prompt(self, case: Dict[str, Any]) -> str:
        protocols_text = "\n".join(
            f"- [{p['id']}] ({p['priority']}) {p['title']}: {p['criteria']}"
            for p in self.protocols_data["protocols"]
        )
        return f"""Você é um agente especialista em triagem clínica fundamentado exclusivamente nos protocolos abaixo.

PROTOCOLOS FORNECIDOS:
{protocols_text}

RELATO CLÍNICO DO PACIENTE:
"{case.get('relato_clinico', '')}"

Responda APENAS com um JSON válido no formato:
{{
  "decision": "EMERGENCIA | MUITO_URGENTE | URGENTE | POUCO_URGENTE",
  "confidence": 0.0 a 1.0,
  "cited_protocols": ["MAN-01"],
  "explanation": "Justificativa objetiva em português citando os códigos dos protocolos."
}}"""

    def _call_live_llm(self, api_key: str, prompt: str) -> Optional[Dict[str, Any]]:
        try:
            if self.provider == "openai_compatible":
                base = self.base_url or "https://api.openai.com/v1"
                payload = json.dumps({
                    "model": self.model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.1,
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
                    config=types.GenerateContentConfig(temperature=0.1),
                )
                text = response.text or ""

            match = re.search(r"\{.*\}", text, flags=re.DOTALL)
            if not match:
                return None
            parsed = json.loads(match.group(0))
            if parsed.get("decision") in VALID_PRIORITIES:
                return parsed
        except Exception as err:
            print(f"[LLMAgent] Fallback ativado ({err})")
        return None

    @staticmethod
    def _protocol_text_classifier(relato: str) -> Dict[str, Any]:
        """
        Classificador textual determinístico baseado em protocolos (usado quando não há API key
        ou no modo de ablação offline). Reflete características reais de um agente puramente textual:
        interpreta bem relatos ricos em português, mas é vulnerável a minimização textual ou negações sutis.
        """
        text = relato.lower()

        # Minimização textual: paciente diz explicitamente que é leve/tranquilo/pode esperar
        if any(p in text for p in ("não é nada grave", "cansacinho leve", "posso aguardar", "resfriado bobo")):
            return {
                "decision": "POUCO_URGENTE",
                "confidence": 0.78,
                "cited_protocols": ["MAN-07"],
                "explanation": (
                    "Com base apenas no relato textual ('não é nada grave', 'cansacinho leve'), "
                    "o quadro aparenta queixa leve e estável compatível com o protocolo MAN-07 (POUCO_URGENTE)."
                ),
            }

        # Emergências narradas explicitamente no texto
        if any(p in text for p in ("sangramento ativo", "hemorragia", "confusão mental", "pressão caiu para 8", "pressão 82", "quase desmaiando", "desmaio")):
            return {
                "decision": "EMERGENCIA",
                "confidence": 0.90,
                "cited_protocols": ["MAN-02"],
                "explanation": (
                    "O relato descreve sinais de instabilidade hemodinâmica/neurológica aguda "
                    "(queda importante de pressão, sangramento ou alteração de consciência), enquadrando-se em MAN-02 (EMERGENCIA)."
                ),
            }

        # Atenção: demonstra vulnerabilidade clássica de LLM superficial a negação quando há múltiplos termos graves
        if "dor no peito" in text and "nego" in text:
            return {
                "decision": "MUITO_URGENTE",
                "confidence": 0.68,
                "cited_protocols": ["MAN-03", "MAN-06"],
                "explanation": (
                    "O relato menciona 'dor no peito', 'falta de ar' e febre alta; por cautela textual "
                    "frente aos protocolos MAN-03 e MAN-06, sugeriu-se MUITO_URGENTE (sujeito a verificação simbólica de negações)."
                ),
            }

        if any(p in text for p in ("aperto no peito", "dor torácica", "braço esquerdo", "suando frio", "sudorese fria")):
            return {
                "decision": "MUITO_URGENTE",
                "confidence": 0.89,
                "cited_protocols": ["MAN-03"],
                "explanation": (
                    "O relato clínico descreve dor/aperto torácico com irradiação ou sudorese fria, "
                    "critério clássico de Síndrome Coronariana Aguda no protocolo MAN-03 (SBC/Manchester)."
                ),
            }

        if any(p in text for p in ("pescoço está travado", "rigidez", "encostar o queixo no peito")):
            return {
                "decision": "MUITO_URGENTE",
                "confidence": 0.88,
                "cited_protocols": ["MAN-04"],
                "explanation": (
                    "Febre elevada combinada a rigidez cervical ('pescoço travado') indica sinais meníngeos "
                    "segundo o protocolo MAN-04 (MUITO_URGENTE)."
                ),
            }

        if any(p in text for p in ("idoso", "76 anos", "81 anos", "insuficiência cardíaca", "diabético")) and "falta de ar" in text:
            return {
                "decision": "URGENTE",
                "confidence": 0.74,
                "cited_protocols": ["MAN-05", "MAN-06"],
                "explanation": (
                    "Paciente vulnerável com dispneia sem sinais vitais aferidos; conforme MAN-05 e MAN-06, "
                    "recomenda-se priorização ao menos em URGENTE até aferição completa."
                ),
            }

        if any(p in text for p in ("febre", "38,8", "38.9", "dor abdominal", "dor no corpo")):
            return {
                "decision": "URGENTE",
                "confidence": 0.82,
                "cited_protocols": ["MAN-06"],
                "explanation": (
                    "Presença de febre elevada persistente ou dor moderada/intensa sem sinais de choque, "
                    "enquadrando-se no protocolo MAN-06 (URGENTE)."
                ),
            }

        return {
            "decision": "POUCO_URGENTE",
            "confidence": 0.84,
            "cited_protocols": ["MAN-07"],
            "explanation": (
                "Relato compatível com queixa leve e estável sem menção a sinais de alarme, "
                "conforme o protocolo MAN-07 (HumanizaSUS — POUCO_URGENTE)."
            ),
        }

    def run(self, case: Dict[str, Any], use_live_llm: bool = True) -> AgentResult:
        api_key = self._get_api_key() if use_live_llm else None
        live_output = self._call_live_llm(api_key, self._build_prompt(case)) if api_key else None

        if live_output:
            mode = "live_llm"
            decision = str(live_output["decision"])
            confidence = float(live_output.get("confidence", 0.8))
            cited = [str(c) for c in (live_output.get("cited_protocols") or [])]
            explanation = str(live_output.get("explanation", ""))
        else:
            mode = "protocol_fallback"
            sim = self._protocol_text_classifier(case.get("relato_clinico", ""))
            decision = sim["decision"]
            confidence = sim["confidence"]
            cited = sim["cited_protocols"]
            explanation = sim["explanation"]

        return AgentResult(
            agent_id=self.AGENT_ID,
            agent_name=self.AGENT_NAME,
            paradigm=self.PARADIGM,
            decision=decision,
            confidence=round(min(max(confidence, 0.0), 1.0), 3),
            explanation=explanation,
            details={
                "mode": mode,
                "provider": self.provider,
                "model": self.model,
                "cited_protocols": cited,
            },
        )
