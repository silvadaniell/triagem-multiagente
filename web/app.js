let allCases = [];
let selectedCase = null;
let currentFilter = "all";

const CATEGORY_LABELS = {
  facil: "Fácil",
  ambiguo: "Ambíguo",
  dados_faltantes: "Dados Faltantes",
  conflito: "Conflito",
  custom: "Customizado",
};

const SYMPTOM_LABELS = {
  dor_toracica: "Dor torácica",
  irradiacao: "Irradiação",
  sudorese: "Sudorese fria",
  dispneia: "Dispneia",
  rigidez_nuca: "Rigidez de nuca",
  alteracao_consciencia: "Alt. consciência",
  sangramento_ativo: "Sangramento ativo",
  dor_intensa: "Dor intensa",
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
  if (!currentFilter) {
    container.innerHTML = `<div class="list-empty">Nenhum item selecionado</div>`;
    return;
  }

  const filtered =
    currentFilter === "all"
      ? allCases
      : allCases.filter((c) => c.category === currentFilter);

  if (filtered.length === 0) {
    container.innerHTML = `<div class="list-empty">Nenhum item encontrado</div>`;
    return;
  }

  container.innerHTML = filtered
    .map(
      (c) => `
      <button class="case-item ${selectedCase && selectedCase.id === c.id ? "selected" : ""}" data-id="${esc(c.id)}">
        <div class="case-item-top">
          <span class="case-code">${esc(c.id)} · ${esc(CATEGORY_LABELS[c.category] || c.category)}</span>
          ${c.expected_conflict ? '<span class="badge-conflict-mini">Conflito</span>' : ""}
        </div>
        <div class="case-item-title">${esc(c.title)}</div>
      </button>
    `
    )
    .join("");

  container.querySelectorAll(".case-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (selectedCase && selectedCase.id === btn.dataset.id) {
        clearSelectedCase();
        return;
      }
      const found = allCases.find((item) => item.id === btn.dataset.id);
      if (found) selectCase(found);
    });
  });
}

function clearSelectedCase() {
  selectedCase = null;
  document.getElementById("case-detail-card").classList.add("hidden");
  document.getElementById("empty-case-state").classList.remove("hidden");
  const resultEl = document.getElementById("result-container");
  resultEl.classList.add("hidden");
  resultEl.innerHTML = "";
  renderCasesList();
}

function selectCase(caseObj) {
  selectedCase = caseObj;
  document.getElementById("empty-case-state").classList.add("hidden");
  document.getElementById("case-detail-card").classList.remove("hidden");

  const resultEl = document.getElementById("result-container");
  resultEl.classList.add("hidden");
  resultEl.innerHTML = "";

  renderCasesList();

  document.getElementById("case-category-pill").textContent = `${caseObj.id} · ${
    CATEGORY_LABELS[caseObj.category] || caseObj.category
  }`;
  document.getElementById("case-title").textContent = caseObj.title;
  document.getElementById("case-narrative").textContent = caseObj.relato_clinico;

  const vitalsEl = document.getElementById("case-vitals");
  const data = caseObj.structured_data || {};
  const fields = [
    ["Idade", data.idade, "anos"],
    [
      "Comorbidade",
      data.comorbidade === null || data.comorbidade === undefined
        ? null
        : data.comorbidade
          ? "Sim"
          : "Não",
      "",
    ],
    ["SpO2", data.spo2, "%"],
    ["PAS", data.pas, "mmHg"],
    ["FC", data.fc, "bpm"],
    ["Temp", data.temperatura, "°C"],
  ];

  const presentTags = [];
  const missingNames = [];

  fields.forEach(([label, val, unit]) => {
    if (val === null || val === undefined) {
      missingNames.push(label);
    } else {
      presentTags.push(
        `<span class="vital-tag">${esc(label)}: ${esc(val)}${unit ? " " + unit : ""}</span>`
      );
    }
  });

  Object.entries(SYMPTOM_LABELS).forEach(([key, label]) => {
    if (data[key] === true) {
      presentTags.push(`<span class="vital-tag">${esc(label)}</span>`);
    }
  });

  if (missingNames.length > 0) {
    presentTags.push(
      `<span class="vital-tag missing-summary">Não aferidos: ${esc(missingNames.join(", "))}</span>`
    );
  }

  vitalsEl.innerHTML = presentTags.join("");
}

function renderAgentBody(agent) {
  const d = agent.details || {};

  if (agent.agent_id === "rules") {
    const trace = (d.rule_trace || [])
      .map(
        (r) =>
          `<li><code>${esc(r.rule_id)}</code> ${esc(r.condition)} → <strong>${esc(r.derived)}</strong></li>`
      )
      .join("");
    return `<ul class="clean-list">${trace}</ul>`;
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
      ? `<div class="subtle-note">Marginalizadas: ${esc(d.marginalized_variables.join(", "))}</div>`
      : "";
    return `<div class="prob-stack">${bars}</div>${marg}`;
  }

  if (agent.agent_id === "llm") {
    const cited = (d.cited_protocols || [])
      .map((p) => `<span class="mini-tag">${esc(p)}</span>`)
      .join("");
    const isLive = d.mode === "live_llm";
    return `
      <p class="agent-body-text">${esc(agent.explanation)}</p>
      <div class="tag-row">
        ${cited}
        <span class="mini-tag ${isLive ? "live" : ""}">${isLive ? `LLM real · ${esc(d.model)}` : "Modo offline"}</span>
      </div>
    `;
  }

  if (agent.agent_id === "neuro_symbolic") {
    const extracted = Object.entries(d.extracted_from_text || {})
      .map(([k, v]) => `${SYMPTOM_LABELS[k] || k}=${v}`)
      .join(", ");
    const negs = (d.negated_terms || []).join(", ");
    const contras = (d.contradictions || []).join(" ");
    const trace = (d.symbolic_rule_trace || [])
      .map((r) => `<code>${esc(r.rule_id)}</code>→${esc(r.derived)}`)
      .join(" · ");
    const isLive = d.extraction_mode === "llm_structured_extraction";

    return `
      <ul class="clean-list">
        <li><strong>Extração:</strong> ${esc(extracted || "apenas campos estruturados")}</li>
        ${negs ? `<li><strong>Negações:</strong> ${esc(negs)}</li>` : ""}
        ${contras ? `<li style="border-color:#ef4444;color:#b91c1c;"><strong>Contradição:</strong> ${esc(contras)}</li>` : ""}
        <li><strong>Inferência:</strong> ${trace}</li>
      </ul>
      <div class="tag-row">
        <span class="mini-tag ${isLive ? "live" : ""}">${isLive ? "Extração via LLM" : "Extração NLP"}</span>
      </div>
    `;
  }

  return `<p class="agent-body-text">${esc(agent.explanation)}</p>`;
}

function renderResultHTML(result, expectedRationale) {
  const conflict = result.conflict;
  const resolution = result.resolution;

  const statusStrip = conflict.has_conflict
    ? `
      <div class="conflict-strip">
        <div class="conflict-strip-title">
          <span>Conflito detectado (${conflict.unique_decisions.join(" × ")}) · ${esc(resolution.policy_name)}</span>
          <span class="mini-tag">${esc(resolution.policy_id)}</span>
        </div>
        <div>${esc(resolution.resolution_rationale)}</div>
      </div>
    `
    : `
      <div class="consensus-strip">
        <strong>Consenso unânime</strong> — ${esc(resolution.resolution_rationale)}
      </div>
    `;

  const expectedBadge = result.expected_decision
    ? `<span class="gabarito-tag ${result.matches_expected ? "gabarito-ok" : "gabarito-fail"}">
        ${result.matches_expected ? "✓ Gabarito:" : "✗ Esperado:"} ${esc(result.expected_decision)}
      </span>`
    : "";

  const agentCards = Object.values(result.agents)
    .map(
      (agent) => `
      <div class="agent-card">
        <div class="agent-card-top">
          <div>
            <div class="agent-name">${esc(agent.agent_name)}</div>
            <div class="agent-meta">${esc(agent.paradigm.split("(")[0].trim())}</div>
          </div>
          <span class="risk-badge risk-${esc(agent.decision)}">${esc(agent.decision)} · ${Math.round(agent.confidence * 100)}%</span>
        </div>
        ${renderAgentBody(agent)}
      </div>
    `
    )
    .join("");

  const gabaritoDrawer = expectedRationale
    ? `
      <details class="config-drawer">
        <summary>Ver justificativa do gabarito</summary>
        <p class="agent-body-text">${esc(expectedRationale)}</p>
      </details>
    `
    : "";

  return `
    <div class="card">
      <div class="decision-header">
        <div class="decision-title-group">
          <span class="subtle-note" style="font-weight:600;text-transform:uppercase;">Decisão final</span>
          <span class="risk-badge risk-${esc(result.final_decision)}" style="font-size:13px;">
            ${esc(result.final_decision_label)}
          </span>
        </div>
        ${expectedBadge}
      </div>
      <div class="card-body">
        ${statusStrip}
        <div class="agents-grid">${agentCards}</div>
        ${gabaritoDrawer}
      </div>
    </div>
  `;
}

async function runSelectedCase() {
  if (!selectedCase) return;
  const enabled = getEnabledAgents();
  const container = document.getElementById("result-container");
  container.classList.remove("hidden");

  if (enabled.length === 0) {
    container.innerHTML = `<div class="card empty-state"><div class="empty-state-title">Nenhum agente selecionado</div><p class="empty-state-sub">Marque ao menos um agente nas opções acima e clique em <strong>Executar</strong>.</p></div>`;
    return;
  }

  container.innerHTML = `<div class="card"><div class="card-body"><p class="muted">Executando agentes...</p></div></div>`;

  const response = await fetch("/api/triage", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      caseId: selectedCase.id,
      enabledAgents: enabled,
      useLiveLlm: isLiveLlmEnabled(),
    }),
  });
  const data = await response.json();
  container.innerHTML = renderResultHTML(data, selectedCase.expected_rationale);
}

async function runAblation() {
  const out = document.getElementById("ablation-output");
  out.innerHTML = `<p class="muted">Executando 9 configurações × 12 casos...</p>`;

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
            <th>Faltantes</th>
            <th>Conflito</th>
            <th>Conflitos</th>
            <th>Erros</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
  `;
}

async function init() {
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

  document.querySelectorAll("#category-filters .pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      const clickedFilter = pill.dataset.filter;
      if (currentFilter === clickedFilter) {
        pill.classList.remove("active");
        currentFilter = null;
        clearSelectedCase();
        return;
      }

      document.querySelectorAll("#category-filters .pill").forEach((p) => p.classList.remove("active"));
      pill.classList.add("active");
      currentFilter = clickedFilter;

      if (selectedCase && currentFilter !== "all" && selectedCase.category !== currentFilter) {
        clearSelectedCase();
      } else {
        renderCasesList();
      }
    });
  });

  const guideModal = document.getElementById("guide-modal");
  const openGuide = () => guideModal.classList.remove("hidden");
  const closeGuide = () => guideModal.classList.add("hidden");

  document.getElementById("btn-open-guide").addEventListener("click", openGuide);
  document.getElementById("btn-close-guide").addEventListener("click", closeGuide);
  guideModal.addEventListener("click", (e) => {
    if (e.target === guideModal) closeGuide();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !guideModal.classList.contains("hidden")) {
      closeGuide();
    }
  });

  document.getElementById("btn-run-case").addEventListener("click", runSelectedCase);

  document.getElementById("btn-run-ablation").addEventListener("click", runAblation);

  document.getElementById("custom-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const numOrNull = (id) => {
      const v = document.getElementById(id).value.trim();
      return v === "" ? null : Number(v);
    };
    const comorbVal = document.getElementById("c-comorb").value;

    const payload = {
      title: "Caso Customizado (Demo)",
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
      target.innerHTML = `<div class="conflict-strip">${esc(data.error || "Erro na análise")}</div>`;
      return;
    }
    target.innerHTML = renderResultHTML(data, "");
  });

  const response = await fetch("/api/cases");
  const payload = await response.json();
  allCases = payload.cases || [];
  clearSelectedCase();
}

init();
