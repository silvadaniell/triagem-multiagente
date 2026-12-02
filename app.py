import json
import os
from pathlib import Path
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from dotenv import load_dotenv
from src.orchestrator import ALL_AGENT_IDS, MultiAgentOrchestrator
from run_ablation import run_ablation_study

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"
CASES_PATH = BASE_DIR / "cases" / "synthetic_cases.json"
PROTOCOLS_PATH = BASE_DIR / "protocols" / "manchester_protocols.json"

app = Flask(__name__, static_folder=str(WEB_DIR), static_url_path="")
CORS(app)

orchestrator = MultiAgentOrchestrator()


def _load_cases_data():
    return json.loads(CASES_PATH.read_text(encoding="utf-8"))


@app.route("/")
def serve_index():
    return send_from_directory(WEB_DIR, "index.html")


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "agents": list(ALL_AGENT_IDS)}), 200


@app.route("/api/protocols", methods=["GET"])
def get_protocols():
    data = json.loads(PROTOCOLS_PATH.read_text(encoding="utf-8"))
    return jsonify(data), 200


@app.route("/api/cases", methods=["GET"])
def get_cases():
    return jsonify(_load_cases_data()), 200


@app.route("/api/triage", methods=["POST"])
def run_triage():
    payload = request.get_json(silent=True) or {}
    enabled_agents = payload.get("enabledAgents") or list(ALL_AGENT_IDS)
    use_live_llm = bool(payload.get("useLiveLlm", True))

    case_id = payload.get("caseId")
    if case_id:
        cases = _load_cases_data()["cases"]
        case = next((c for c in cases if c["id"] == case_id), None)
        if not case:
            return jsonify({"error": f"Caso '{case_id}' não encontrado."}), 404
    else:
        relato = str(payload.get("relato_clinico", "")).strip()
        structured = payload.get("structured_data") or {}
        if not relato and not any(v is not None and v != "" for v in structured.values()):
            return jsonify({"error": "Informe o relato clínico ou pelo menos um sinal vital/sintoma."}), 400
        case = {
            "id": "CUSTOM",
            "title": str(payload.get("title") or "Caso Clínico Customizado"),
            "category": "custom",
            "relato_clinico": relato,
            "structured_data": structured,
        }

    result = orchestrator.run_case(
        case=case,
        enabled_agents=enabled_agents,
        use_live_llm=use_live_llm,
    )
    return jsonify(result), 200


@app.route("/api/ablation", methods=["GET"])
def get_ablation():
    use_live = request.args.get("live", "false").lower() in ("1", "true", "yes")
    report = run_ablation_study(use_live_llm=use_live)
    return jsonify(report), 200


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "true").lower() in ("1", "true", "yes")
    app.run(host="0.0.0.0", port=port, debug=debug)
