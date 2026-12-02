# TriagemIA — Sistema Multiagente de Triagem Clínica (Protocolo de Manchester)

Projeto executável de Inteligência Artificial (Mestrado) combinando **4 paradigmas distintos de IA** em um sistema multiagente cooperativo com detecção e resolução explícita de conflitos, base de **12 casos sintéticos** e **estudo de ablação automatizado**.

## Os 4 Agentes Implementados

| Agente | Arquivo | Paradigma | Como explica |
| :--- | :--- | :--- | :--- |
| **1. Regras** | `src/agents/rule_agent.py` | Motor simbólico *forward-chaining* (15 regras em 2 camadas) | Rastro exato de regras disparadas (`R01..R15`) e fatos derivados |
| **2. Rede Bayesiana** | `src/agents/bayesian_agent.py` | DAG de 6 nós com inferência exata e marginalização de dados faltantes | Probabilidades posteriores $P(\text{Prioridade} \mid \mathbf{e})$ e variáveis marginalizadas |
| **3. LLM (Protocolos)** | `src/agents/llm_agent.py` | Modelo de linguagem fundamentado em `protocols/manchester_protocols.json` | Justificativa textual citando os códigos dos protocolos (`MAN-01..MAN-08`) |
| **4. Neuro-Simbólico** | `src/agents/neuro_symbolic_agent.py` | Extração estruturada de fatos/negações/vitais do texto + validação e inferência no motor simbólico | Fatos extraídos + negações/contradições + rastro simbólico encadeado |

**Orquestração & Conflitos:** `src/orchestrator.py` detecta discordâncias entre os 4 agentes e aplica políticas auditáveis baseadas no princípio clínico da não-subtriagem (`MAN-08`):
- `POL-01`: Segurança Vital — precedência simbólica em `EMERGENCIA`
- `POL-02` / `POL-02B`: Resgate Neuro-Simbólico de relato livre e desambiguação de negações
- `POL-03`: Calibração Probabilística via Rede Bayesiana sob dados vitais faltantes
- `POL-04`: Consenso ponderado conservador

## Base de Casos e Protocolos

- **Protocolos oficiais:** `protocols/manchester_protocols.json` (*Manchester Triage Group*, *Ministério da Saúde — HumanizaSUS* e *Diretriz SBC*).
- **Base sintética (12 casos com gabarito):** `cases/synthetic_cases.json`
  - 3 casos **fáceis** (`TRI-01` a `TRI-03`)
  - 3 casos **ambíguos** em texto livre / negações (`TRI-04` a `TRI-06`)
  - 3 casos com **dados faltantes** (`TRI-07` a `TRI-09`)
  - 3 casos de **conflito explícito entre agentes** (`TRI-10` a `TRI-12`) — ideais para a Demo de 10 min

## Como Rodar

### Opção 1 — Com Docker (1 comando)
```bash
cp .env.example .env
docker compose up --build
```
Acesse a interface interativa da Demo em: **`http://localhost:5000`**

### Opção 2 — Localmente com Python 3.10+
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```
Acesse **`http://localhost:5000`**.

> **Nota sobre LLM:** o sistema já funciona 100% no modo offline reprodutível sem chave de API. Para ativar LLM real nos agentes **LLM** e **Neuro-Simbólico**, preencha `LLM_API_KEY` (Gemini ou provedor OpenAI-compatível) no arquivo `.env`.

## Executar o Teste de Ablação (CLI)
```bash
python run_ablation.py
```
Gera a tabela comparativa (Sistema Completo, `-Regras`, `-BN`, `-LLM`, `-Neuro-Simbólico` e baselines isolados) no terminal e salva o JSON detalhado em `cases/ablation_results.json`.

## Executar os Testes Automatizados
```bash
python -m unittest discover -s tests -v
```
