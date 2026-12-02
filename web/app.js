let allCases = [];
let selectedCase = null;
let currentFilter = "all";

const CATEGORY_LABELS = {
  facil: "Fácil",
  ambiguo: "Ambíguo",
  dados_faltantes: "Dados Faltantes",
  conflito: "Conflito entre Agentes",
  custom: "Customizado",
};

function esc(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function getEnabledAgents() {
  return Array.from(
    document.querySelectorAll('.agent-toggles input[value]:checked')
  ).map((el) => el.value);
}

function isLiveLlmEnabled() {
  const el = document.getElementById("toggle-live-llm");
  return el ? el.checked : false;
}

function renderCasesList() {
  const container = document.getElementById("cases-list");
  const filtered =
    currentFilter === "all"
      ? allCases
      : allCases.filter((c) => c.category === currentFilter);

  container.innerHTML = filtered
    .map(
      (c) => `
      <button class="case-item ${selectedCase && selectedCase.id === c.id ? "selected" : ""}" data-id="${esc(c.id)}">
        <div class="case-item-top">
          <span class="case-code">${esc(c.id)} • ${esc(CATEGORY_LABELS[c.category] || c.category)}</span>
          ${c.expected_conflict ? '<span class="badge-conflict-mini">CONFLITO</span>' : ""}
        </div>
        <div class="case-item-title">${esc(c.title)}</div>
      </button>
    `
    )
    .join("");

  container.querySelectorAll(".case-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      const found = allCases.find((item) => item.id === btn.dataset.id);
      if (found) selectCase(found);
    });
  });
}

function selectCase(caseObj) {
  selectedCase = caseObj;
  renderCasesList();

  document.getElementById("case-category-pill").textContent = `${caseObj.id} • ${
    CATEGORY_LABELS[caseObj.category] || caseObj.category
  }`;
  document.getElementById("case-title").textContent = caseObj.title;
  document.getElementById("case-narrative").textContent = caseObj.relato_clinico;

  const vitalsEl = document.getElementById("case-vitals");
  const data = caseObj.structured_data || {};
  const displayFields = [
    ["Idade", data.idade, "anos"],
    ["Comorbidade", data.comorbidade === null || data.comorbidade === undefined ? null : data.comorbidade ? "Sim" : "Não", ""],
    ["SpO2", data.spo2, "%"],
    ["PAS", data.pas, "mmHg"],
    ["FC", data.fc, "bpm"],
    ["Temp", data.temperatura, "°C"],
  ];

  const chips = displayFields.map(([label, val, unit]) => {
    if (val === null || val === undefined) {
      return `<span class="vital-chip missing">${esc(label)}: não aferido</span>`;
    }
    return `<span class="vital-chip">${esc(label)}: <strong>${esc(val)}${unit ? " " + unit : ""}</strong></span>`;
  });

  const activeSymptoms = Object.entries(data)
    .filter(([k, v]) => v === true && !["comorbidade"].includes(k))
    .map(([k]) => `<span class="vital-chip">${esc(k)}=True</span>`);

  vitalsEl.innerHTML = [...chips, ...activeSymptoms].join("");
  runSelectedCase();
}

function renderAgentDetails(agent) {
  const d = agent.details || {};

  if (agent.agent_id === "rules") {
    const trace = (d.rule_trace || [])
      .map(
        (r) =>
          `<li class="trace-item"><strong>${esc(r.rule_id)}</strong> [${esc(r.protocol)}]: ${esc(r.condition)} → <strong>${esc(r.derived)}</strong></li>`
      )
      .join("");
    return `<ul class="trace-list">${trace}</ul>`;
  }

  if (agent.agent_id === "bayesian") {
    const posteriors = d.posteriors || {};
    const bars = Object.entries(posteriors)
      .sort((a, b) => b[1] - a[1])
      .map(
        ([label, prob]) => `
        <div class="prob-row">
          <span>${esc(label)}</span>
          <div class="prob-track"><div class="prob-fill" style="width: ${(prob * 100).toFixed(1)}%"></div></div>
          <span>${(prob * 100).toFixed(1)}%</span>
        </div>
      `
      )
      .join("");
    const marg = (d.marginalized_variables || []).length
      ? `<div class="trace-item" style="margin-top:8px;">Marginalizadas (faltantes): <strong>${esc(d.marginalized_variables.join(", "))}</strong></div>`
      : "";
    return `<div>${bars}${marg}</div>`;
  }

  if (agent.agent_id === "llm") {
    const cited = (d.cited_protocols || [])
      .map((p) => `<span class="vital-chip">${esc(p)}</span>`)
      .join(" ");
    return `<div class="vitals-grid">${cited}<span class="vital-chip">modo: ${esc(d.mode)}</span></div>`;
  }

  if (agent.agent_id === "neuro_symbolic") {
    const extracted = Object.entries(d.extracted_from_text || {})
      .map(([k, v]) => `${k}=${v}`)
      .join(", ");
    const negs = (d.negated_terms || []).join(", ");
    const contras = (d.contradictions || []).join(" ");
    const trace = (d.symbolic_rule_trace || [])
      .map((r) => `${r.rule_id}→${r.derived}`)
      .join(" | ");
    return `
      <ul class="trace-list">
        <li class="trace-item"><strong>Extraído do texto:</strong> ${esc(extracted || "nenhum novo fato")}</li>
        ${negs ? `<li class="trace-item"><strong>Negações:</strong> ${esc(negs)}</li>` : ""}
        ${contras ? `<li class="trace-item" style="border-color:#fca5a5;background:#fef2f2;color:#991b1b;"><strong>Contradição:</strong> ${esc(contras)}</li>` : ""}
        <li class="trace-item"><strong>Inferência simbólica:</strong> ${esc(trace)}</li>
      </ul>
    `;
  }

  return "";
}

function renderResultHTML(result, expectedRationale) {
  const conflict = result.conflict;
  const resolution = result.resolution;

  const conflictBlock = conflict.has_conflict
    ? `
      <div class="conflict-banner">
        <div class="row-between">
          <strong>⚠️ Conflito entre Agentes Detectado (${conflict.unique_decisions.join(" × ")})</strong>
          <span class="vital-chip">${esc(resolution.policy_id)}</span>
        </div>
        <p style="margin: 8px 0 6px; font-size: 13px;"><strong>Política aplicada:</strong> ${esc(resolution.policy_name)}</p>
        <p style="margin: 0; font-size: 13px; line-height: 1.5;">${esc(resolution.resolution_rationale)}</p>
      </div>
    `
    : `
      <div class="consensus-banner">
        <strong>✓ Consenso entre os Agentes (${esc(resolution.policy_id)})</strong>
        <p style="margin: 6px 0 0; font-size: 13px;">${esc(resolution.resolution_rationale)}</p>
      </div>
    `;

  const expectedBadge =
    result.expected_decision
      ? `<span class="vital-chip" style="background:${result.matches_expected ? "#f0fdf4" : "#fef2f2"};color:${result.matches_expected ? "#15803d" : "#b91c1c"};border-color:${result.matches_expected ? "#bbf7d0" : "#fecaca"};">
          ${result.matches_expected ? "✓ Bate com o Gabarito" : "✗ Divergiu do Gabarito"} (${esc(result.expected_decision)})
        </span>`
      : "";

  const agentCards = Object.values(result.agents)
    .map(
      (agent) => `
      <div class="agent-card">
        <div class="agent-card-top">
          <div>
            <div class="agent-name">${esc(agent.agent_name)}</div>
            <div class="agent-paradigm">${esc(agent.paradigm)}</div>
          </div>
          <span class="risk-badge risk-${esc(agent.decision)}">${esc(agent.decision)} (${Math.round(agent.confidence * 100)}%)</span>
        </div>
        <p class="agent-exp">${esc(agent.explanation)}</p>
        ${renderAgentDetails(agent)}
      </div>
    `
    )
    .join("");

  return `
    <div class="card">
      <div class="card-header row-between">
        <div>
          <div class="section-label" style="margin-bottom:4px;">Decisão Final do Orquestrador</div>
          <span class="risk-badge risk-${esc(result.final_decision)}" style="font-size:14px;">
            ${esc(result.final_decision_label)}
          </span>
        </div>
        ${expectedBadge}
      </div>
      <div class="card-body">
        ${conflictBlock}
        ${expectedRationale ? `<div class="narrative-box"><div class="section-label">Justificativa do Gabarito</div><p>${esc(expectedRationale)}</p></div>` : ""}
        <div class="agents-grid">${agentCards}</div>
      </div>
    </div>
  `;
}

async function runSelectedCase() {
  if (!selectedCase) return;
  const container = document.getElementById("result-container");
  container.classList.remove("hidden");
  container.innerHTML = `<div class="card"><div class="card-body"><p class="muted">Executando agentes...</p></div></div>`;

  const response = await fetch("/api/triage", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      caseId: selectedCase.id,
      enabledAgents: getEnabledAgents(),
      useLiveLlm: isLiveLlmEnabled(),
    }),
  });
  const data = await response.json();
  container.innerHTML = renderResultHTML(data, selectedCase.expected_rationale);
}

async function runAblation() {
  const out = document.getElementById("ablation-output");
  out.innerHTML = `<p class="muted">Executando 9 configurações × 12 casos sintéticos...</p>`;

  const response = await fetch("/api/ablation");
  const report = await response.json();

  const rows = report.configs
    .map((row) => {
      const ca = row.category_accuracy;
      const fails = row.failed_cases.map((f) => `${f.case_id} (${f.got}≠${f.expected})`).join(", ");
      return `
        <tr class="${row.id === "full" ? "full-row" : ""}">
          <td>${esc(row.label)}</td>
          <td>${row.correct}/${row.total}</td>
          <td><strong>${row.accuracy_pct}%</strong></td>
          <td>${ca.facil}%</td>
          <td>${ca.ambiguo}%</td>
          <td>${ca.dados_faltantes}%</td>
          <td>${ca.conflito}%</td>
          <td>${row.conflicts_detected}</td>
          <td style="font-size:11px;color:#b91c1c;">${esc(fails || "—")}</td>
        </tr>
      `;
    })
    .join("");

  out.innerHTML = `
    <div style="overflow-x:auto;">
      <table class="ablation-table">
        <thead>
          <tr>
            <th>Configuração</th>
            <th>Acertos</th>
            <th>Geral</th>
            <th>Fácil</th>
            <th>Ambíguo</th>
            <th>Dados Faltantes</th>
            <th>Conflito</th>
            <th>Conflitos Detectados</th>
            <th>Casos com Erro</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
  `;
}

async function init() {
  // Tabs
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => {
        b.classList.remove("active");
        b.setAttribute("aria-selected", "false");
      });
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      btn.setAttribute("aria-selected", "true");
      document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
    });
  });

  // Filters
  document.querySelectorAll("#category-filters .pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      document.querySelectorAll("#category-filters .pill").forEach((p) => p.classList.remove("active"));
      pill.classList.add("active");
      currentFilter = pill.dataset.filter;
      renderCasesList();
    });
  });

  document.getElementById("btn-run-case").addEventListener("click", runSelectedCase);
  document.querySelectorAll(".agent-toggles input").forEach((cb) => {
    cb.addEventListener("change", runSelectedCase);
  });

  document.getElementById("btn-run-ablation").addEventListener("click", runAblation);

  document.getElementById("custom-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const numOrNull = (id) => {
      const v = document.getElementById(id).value.trim();
      return v === "" ? null : Number(v);
    };
    const comorbVal = document.getElementById("c-comorb").value;

    const payload = {
      title: "Caso Customizado (Demo ao Vivo)",
      relato_clinico: document.getElementById("custom-relato").value.trim(),
      structured_data: {
        idade: numOrNull("c-idade"),
        comorbidade: comorbVal === "" ? null : comorbVal === "true",
        spo2: numOrNull("c-spo2"),
        pas: numOrNull("c-pas"),
        fc: numOrNull("c-fc"),
        temperatura: numOrNull("c-temp"),
        dor_toracica: document.getElementById("c-dor-toracica").checked,
        irradiacao: document.getElementById("c-irradiacao").checked,
        sudorese: document.getElementById("c-sudorese").checked,
        dispneia: document.getElementById("c-dispneia").checked,
        rigidez_nuca: document.getElementById("c-rigidez").checked,
        alteracao_consciencia: document.getElementById("c-consciencia").checked,
        sangramento_ativo: document.getElementById("c-sangramento").checked,
      },
      useLiveLlm: true,
    };

    const target = document.getElementById("custom-result-container");
    target.classList.remove("hidden");
    target.innerHTML = `<div class="card"><div class="card-body"><p class="muted">Analisando caso...</p></div></div>`;

    const res = await fetch("/api/triage", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      target.innerHTML = `<div class="conflict-banner">${esc(data.error || "Erro na análise")}</div>`;
      return;
    }
    target.innerHTML = renderResultHTML(data, "");
  });

  // Load cases
  const response = await fetch("/api/cases");
  const payload = await response.json();
  allCases = payload.cases || [];
  if (allCases.length > 0) {
    // Abre direto no caso de conflito TRI-10 ou primeiro caso
    selectCase(allCases[0]);
  }
}

init();
