(() => {
  "use strict";

  const NG = window.NG;
  const main = document.getElementById("main");
  const drawer = document.getElementById("drawer");
  const toastEl = document.getElementById("toast");

  const ROUTES = [
    { id: "visao-geral", label: "Visão geral" },
    { id: "eventos", label: "Eventos de DLP" },
    { id: "roteamento", label: "Roteamento" },
    { id: "chaves", label: "Chaves" },
    { id: "times", label: "Times" },
    { id: "modelos", label: "Modelos" },
  ];
  const ACTIONS = ["bloqueado", "roteado", "mascarado"];
  const ACTION_LABEL = { bloqueado: "Bloqueado", roteado: "Roteado", mascarado: "Mascarado" };

  const ICON = {
    bloqueado: '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.2" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M5.4 5.4l5.2 5.2M10.6 5.4l-5.2 5.2" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>',
    roteado: '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.2" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M4.8 8h5.6M8.4 5.4L11 8l-2.6 2.6" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    mascarado: '<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="2" y="3.4" width="12" height="9.2" rx="2" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M4.8 6.4h6.4M4.8 9.6h3.4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>',
  };

  const state = {
    scope: "Todos",
    filters: { actions: new Set(ACTIONS), team: "", rule: "", q: "", bucket: null },
    sort: { key: "ts", dir: -1 },
    openId: null,
    opener: null,
    policies: NG.POLICIES.map((p) => ({ ...p })),
    ribbon: null,
  };

  const esc = (value) =>
    String(value).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const num = (n) => Math.round(n).toLocaleString("pt-BR");
  const pad = (n) => String(n).padStart(2, "0");
  const usd = (n) => n.toLocaleString("pt-BR", { style: "currency", currency: "USD" });
  const pct = (n, digits = 1) => `${(n * 100).toLocaleString("pt-BR", { minimumFractionDigits: digits, maximumFractionDigits: digits })}%`;

  const timeFmt = new Intl.DateTimeFormat("pt-BR", { timeZone: NG.TZ, hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" });
  const dayFmt = new Intl.DateTimeFormat("pt-BR", { timeZone: NG.TZ, day: "2-digit", month: "2-digit" });
  const fullFmt = new Intl.DateTimeFormat("pt-BR", { timeZone: NG.TZ, day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" });
  const isToday = (date) => dayFmt.format(date) === dayFmt.format(NG.NOW);
  const eventTime = (date) => `${isToday(date) ? "" : `${dayFmt.format(date)} `}${timeFmt.format(date)}`;

  const pill = (action) => `<span class="pill pill--${action}">${ICON[action]}${ACTION_LABEL[action]}</span>`;
  const tag = (label) => `<span class="tag">${esc(label)}</span>`;
  const maskedPrompt = (text) =>
    esc(text).replace(/\[([^\]]+)\]/g, (_, label) => `<span class="tok" aria-label="${label} mascarado">${label}</span>`);

  const bucketLabel = (bucket) =>
    bucket.index === 23 ? `${pad(bucket.hour)}h–agora` : `${pad(bucket.hour)}h–${pad((bucket.hour + 1) % 24)}h`;

  const parseHash = () => {
    const raw = location.hash.replace(/^#\/?/, "");
    const [path, query = ""] = raw.split("?");
    const route = ROUTES.some((r) => r.id === path) ? path : "visao-geral";
    return { route, params: new URLSearchParams(query) };
  };

  const inScope = () => NG.events.filter((e) => state.scope === "Todos" || e.team === state.scope);

  const countBy = (events, keyFn) =>
    events.reduce((acc, e) => {
      const key = keyFn(e);
      return { ...acc, [key]: (acc[key] || 0) + 1 };
    }, {});

  const percentile = (values, p) => {
    const sorted = [...values].sort((a, b) => a - b);
    return sorted.length ? sorted[Math.floor(p * (sorted.length - 1))] : 0;
  };

  const evaluatedFor = (events) => {
    const byTeam = countBy(events, (e) => e.team);
    return Object.entries(byTeam).reduce((sum, [team, count]) => sum + count / NG.detectionRate[team], 0);
  };

  const hourly = (events) =>
    NG.buckets.map((bucket) => {
      const here = events.filter((e) => e.bucket === bucket.index);
      const by = countBy(here, (e) => e.action);
      return { bucket, total: here.length, bloqueado: by.bloqueado || 0, roteado: by.roteado || 0, mascarado: by.mascarado || 0, events: here };
    });

  const topOf = (events, keyFn) => {
    const entries = Object.entries(countBy(events, keyFn)).sort((a, b) => b[1] - a[1]);
    return entries[0] || ["—", 0];
  };

  const viewOverview = () => {
    const events = inScope();
    const by = countBy(events, (e) => e.action);
    const evaluated = Math.round(evaluatedFor(events));
    const avoided = (by.bloqueado || 0) + (by.roteado || 0);
    const p95 = percentile(events.map((e) => e.latency), 0.95);
    const series = hourly(events);
    const peak = series.reduce((best, s) => (s.total > best.total ? s : best), series[0]);
    state.ribbon = { series, peak: peak.bucket.index };
    const [peakTeam] = topOf(peak.events, (e) => e.team);
    const [peakRule, peakRuleCount] = topOf(peak.events, (e) => e.rule.label);
    const entityCounts = Object.entries(countBy(events.flatMap((e) => e.entities.map((label) => ({ label, e }))), (x) => x.label))
      .sort((a, b) => b[1] - a[1])
      .slice(0, 7);
    const entityMax = entityCounts[0] ? entityCounts[0][1] : 1;
    const teamOptions = ["Todos", ...NG.TEAMS.map((t) => t.name)]
      .map((t) => `<option ${t === state.scope ? "selected" : ""}>${esc(t)}</option>`)
      .join("");

    const teamRows = NG.TEAMS.map((team) => {
      const mine = NG.events.filter((e) => e.team === team.name);
      const c = countBy(mine, (e) => e.action);
      const [rule] = topOf(mine, (e) => e.rule.label);
      return `<tr>
        <td><strong>${esc(team.name)}</strong></td>
        <td class="num">${num(mine.length)}</td>
        <td class="num">${num(c.bloqueado || 0)}</td>
        <td class="num">${num(c.roteado || 0)}</td>
        <td class="num">${num(c.mascarado || 0)}</td>
        <td>${esc(rule)}</td>
        <td><a href="#/roteamento?p=${team.policy}">${team.policy}</a></td>
        <td><a href="#/eventos?team=${encodeURIComponent(team.name)}">Ver eventos</a></td>
      </tr>`;
    }).join("");

    return `
      <div class="page-head">
        <div>
          <h1>Visão geral de DLP</h1>
          <p>Decisões do gateway sobre prompts com dado sensível nas últimas 24 horas, até ${timeFmt.format(NG.NOW).slice(0, 5)} de ${dayFmt.format(NG.NOW)}/2026 (horário de Brasília).</p>
        </div>
        <div class="controls">
          <div class="field"><span>Período</span><span class="static">Últimas 24 horas</span></div>
          <label class="field"><span>Time</span><select data-scope>${teamOptions}</select></label>
        </div>
      </div>

      <section class="measures" aria-label="Indicadores de DLP">
        <div class="measure">
          <span class="measure-label">Requisições avaliadas</span>
          <span class="measure-value">${num(evaluated)}</span>
          <span class="measure-formula">Toda requisição que passou pelo guardrail de DLP.</span>
        </div>
        <div class="measure">
          <span class="measure-label">Com dado sensível</span>
          <span class="measure-value">${num(events.length)} <small>${pct(evaluated ? events.length / evaluated : 0)}</small></span>
          <span class="measure-formula">Requisições com detecção ÷ requisições avaliadas.</span>
        </div>
        <div class="measure measure--feature">
          <span class="measure-label">Exposições evitadas</span>
          <span class="measure-value">${num(avoided)} <small>${num(by.bloqueado || 0)} bloqueadas, ${num(by.roteado || 0)} roteadas</small></span>
          <span class="measure-formula">Bloqueios + roteamentos. Mascaramentos não entram e não há estimativa financeira.</span>
        </div>
        <div class="measure">
          <span class="measure-label">Latência adicional p95</span>
          <span class="measure-value">${num(p95)} ms</span>
          <span class="measure-formula">Percentil 95 do tempo gasto pelo guardrail por requisição com detecção.</span>
        </div>
      </section>

      <div class="board">
        <section class="panel" aria-labelledby="h-ribbon">
          <div class="panel-head">
            <h2 id="h-ribbon">Decisões de DLP por hora</h2>
            <div class="legend" aria-hidden="true">
              <span><i style="background:var(--danger-ink)"></i>Bloqueado</span>
              <span><i style="background:var(--orange)"></i>Roteado</span>
              <span><i style="background:var(--sand)"></i>Mascarado</span>
            </div>
          </div>
          <div class="panel-body">
            <div class="ribbon-wrap">${ribbonSvg(series, peak.bucket.index)}</div>
            <div class="readout" id="readout" aria-live="polite">${readoutHtml(series[peak.bucket.index])}</div>
            <div class="peak-callout">
              <p><strong>Pico às ${pad(peak.bucket.hour)}h.</strong> ${num(peak.total)} decisões, ${num(peakRuleCount)} da regra ${esc(peakRule)}, com maior volume no time ${esc(peakTeam)}.</p>
              <button class="btn btn-primary" type="button" data-act="peak" data-bucket="${peak.bucket.index}">Ver eventos do pico</button>
            </div>
          </div>
        </section>

        <section class="panel" aria-labelledby="h-entity">
          <div class="panel-head"><h2 id="h-entity">Exposição por tipo de entidade</h2></div>
          <div class="panel-body">
            <ul class="entity-list">
              ${entityCounts
                .map(
                  ([label, count]) => `<li class="entity-row">
                    <span class="name">${esc(label)}</span><span class="count">${num(count)} ocorrências</span>
                    <span class="entity-bar" aria-hidden="true"><span style="width:${(count / entityMax) * 100}%"></span></span>
                  </li>`,
                )
                .join("")}
            </ul>
            <p class="note" style="margin-top:16px">Uma requisição pode ter mais de uma entidade, por isso a soma passa do total de requisições com dado sensível.</p>
          </div>
        </section>
      </div>

      <div class="board board-wide">
        <section class="panel" aria-labelledby="h-teams">
          <div class="panel-head"><h2 id="h-teams">Decisões por time</h2><p>Todos os times, independente do filtro acima.</p></div>
          <div class="panel-body">
            <div class="table-wrap">
              <table class="tbl tbl--compact">
                <caption class="sr-only">Decisões de DLP por time nas últimas 24 horas</caption>
                <thead><tr><th>Time</th><th class="num">Decisões</th><th class="num">Bloqueadas</th><th class="num">Roteadas</th><th class="num">Mascaradas</th><th>Regra mais acionada</th><th>Política</th><th><span class="sr-only">Ações</span></th></tr></thead>
                <tbody>${teamRows}</tbody>
              </table>
            </div>
          </div>
        </section>
      </div>`;
  };

  const ribbonSvg = (series, peakIndex) => {
    const W = 760, H = 270, L = 38, R = 8, T = 30, B = 28;
    const plotW = W - L - R, plotH = H - T - B;
    const slot = plotW / 24, barW = 20;
    const maxTotal = Math.max(10, ...series.map((s) => s.total));
    const top = Math.max(20, Math.ceil(maxTotal / 20) * 20);
    const y = (v) => T + plotH - (v / top) * plotH;
    const ticks = [0, 1, 2, 3, 4].map((i) => (top / 4) * i);
    const grid = ticks
      .map((t) => `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(t)}" y2="${y(t)}"/><text x="${L - 8}" y="${y(t) + 4}" text-anchor="end">${t}</text>`)
      .join("");
    const bars = series
      .map((s) => {
        const x = L + s.bucket.index * slot + (slot - barW) / 2;
        let acc = 0;
        const segs = ["mascarado", "roteado", "bloqueado"]
          .map((kind) => {
            const v = s[kind];
            if (!v) return "";
            const h = (v / top) * plotH;
            const rect = `<rect class="seg-${kind}" x="${x}" y="${y(acc + v)}" width="${barW}" height="${Math.max(h - 1, 1)}" rx="2"/>`;
            acc += v;
            return rect;
          })
          .join("");
        const label = `${bucketLabel(s.bucket)}: ${s.total} decisões, ${s.bloqueado} bloqueadas, ${s.roteado} roteadas, ${s.mascarado} mascaradas`;
        const hour = s.bucket.index % 3 === 0 ? `<text x="${x + barW / 2}" y="${H - 8}" text-anchor="middle">${pad(s.bucket.hour)}h</text>` : "";
        return `<g class="bar${s.bucket.index === peakIndex ? " is-active" : ""}" tabindex="0" role="img" aria-label="${label}" data-i="${s.bucket.index}">
          <rect class="hit" x="${L + s.bucket.index * slot}" y="${T}" width="${slot}" height="${plotH}"/>${segs}${hour}
        </g>`;
      })
      .join("");
    const px = L + peakIndex * slot + slot / 2;
    const anchor = px > W - 140 ? "end" : "start";
    const lx = anchor === "end" ? px - 8 : px + 8;
    const onset = `<line class="onset" x1="${px}" x2="${px}" y1="${T - 6}" y2="${T + plotH}"/><text class="onset-label" x="${lx}" y="${T - 12}" text-anchor="${anchor}">Pico às ${pad(series[peakIndex].bucket.hour)}h</text>`;
    return `<svg class="ribbon" viewBox="0 0 ${W} ${H}" role="group" aria-label="Decisões de DLP por hora nas últimas 24 horas">${grid}${bars}${onset}</svg>`;
  };

  const readoutHtml = (s) =>
    `<strong>${bucketLabel(s.bucket)}</strong><span>${num(s.total)} decisões</span><span>${num(s.bloqueado)} bloqueadas</span><span>${num(s.roteado)} roteadas</span><span>${num(s.mascarado)} mascaradas</span>`;

  const filteredEvents = () => {
    const f = state.filters;
    const q = f.q.trim().toLowerCase();
    const list = NG.events.filter(
      (e) =>
        f.actions.has(e.action) &&
        (!f.team || e.team === f.team) &&
        (!f.rule || e.rule.id === f.rule) &&
        (f.bucket === null || e.bucket === f.bucket) &&
        (!q || `${e.prompt} ${e.key} ${e.id} ${e.rule.label}`.toLowerCase().includes(q)),
    );
    const { key, dir } = state.sort;
    const value = (e) => (key === "ts" ? e.ts.getTime() : key === "action" ? e.action : key === "rule" ? e.rule.id : key === "team" ? e.team : e.dest || "");
    return list.sort((a, b) => {
      const va = value(a), vb = value(b);
      return (va < vb ? -1 : va > vb ? 1 : 0) * dir;
    });
  };

  const sortHeader = (key, label, extra = "") => {
    const active = state.sort.key === key;
    const aria = active ? (state.sort.dir === 1 ? "ascending" : "descending") : "none";
    const arrow = active ? (state.sort.dir === 1 ? "▲" : "▼") : "↕";
    return `<th ${extra} aria-sort="${aria}"><button class="sort-btn" type="button" data-sort="${key}">${label}<span class="arrow${active ? "" : " is-idle"}" aria-hidden="true">${arrow}</span></button></th>`;
  };

  const resultsHtml = () => {
    const list = filteredEvents();
    const shown = list.slice(0, 60);
    const bucketNote = state.filters.bucket !== null ? ` Filtrando a faixa ${bucketLabel(NG.buckets[state.filters.bucket])}.` : "";
    if (!list.length) {
      return `<div class="empty"><h3>Nenhum evento com estes filtros</h3><p>Amplie o período da busca ou limpe os filtros para ver as ${num(NG.events.length)} decisões das últimas 24 horas.</p><p style="margin-top:16px"><button class="btn" type="button" data-act="clear">Limpar filtros</button></p></div>`;
    }
    const rows = shown
      .map(
        (e) => `<tr data-id="${e.id}" class="${e.id === state.openId ? "is-open" : ""}">
          <td><button class="cell-btn mono" type="button" data-open="${e.id}" aria-label="Abrir evento das ${eventTime(e.ts)}">${eventTime(e.ts)}</button></td>
          <td>${pill(e.action)}</td>
          <td>${esc(e.rule.label)}<br><span class="dim mono">${e.rule.id}</span></td>
          <td>${esc(e.team)}</td>
          <td>${e.dest ? `${esc(e.requested)} → <strong>${esc(e.dest)}</strong>` : `<span class="dim">${esc(e.requested)}</span>`}</td>
          <td><div class="clip">${maskedPrompt(e.prompt)}</div></td>
        </tr>`,
      )
      .join("");
    return `<div class="results-meta"><span id="count">${num(list.length)} de ${num(NG.events.length)} eventos.${bucketNote}${list.length > shown.length ? ` Mostrando os ${shown.length} mais recentes pela ordenação atual.` : ""}</span><button class="btn btn-quiet" type="button" data-act="export">Exportar CSV</button></div>
      <div class="table-wrap"><table class="tbl">
        <caption class="sr-only">Eventos de DLP</caption>
        <thead><tr>${sortHeader("ts", "Hora do evento")}${sortHeader("action", "Ação")}${sortHeader("rule", "Regra")}${sortHeader("team", "Time")}${sortHeader("dest", "Modelo e destino")}<th>Prompt mascarado</th></tr></thead>
        <tbody>${rows}</tbody>
      </table></div>`;
  };

  const viewEvents = () => {
    const f = state.filters;
    const chips = ACTIONS.map(
      (a) => `<button class="chip" type="button" data-chip="${a}" aria-pressed="${f.actions.has(a)}">${ICON[a]}${ACTION_LABEL[a]}</button>`,
    ).join("");
    const teamOpts = ['<option value="">Todos os times</option>', ...NG.TEAMS.map((t) => `<option ${f.team === t.name ? "selected" : ""}>${esc(t.name)}</option>`)].join("");
    const ruleOpts = ['<option value="">Todas as regras</option>', ...Object.values(NG.RULES).map((r) => `<option value="${r.id}" ${f.rule === r.id ? "selected" : ""}>${esc(r.label)}</option>`)].join("");
    return `
      <div class="page-head">
        <div>
          <h1>Eventos de DLP</h1>
          <p>Cada decisão do gateway com a hora em que aconteceu. O texto do prompt aparece sempre mascarado.</p>
        </div>
      </div>
      <section class="panel" aria-label="Eventos de DLP">
        <div class="toolbar">
          <fieldset class="field"><legend>Ação</legend><div class="chips">${chips}</div></fieldset>
          <label class="field"><span>Time</span><select data-filter="team">${teamOpts}</select></label>
          <label class="field"><span>Regra</span><select data-filter="rule">${ruleOpts}</select></label>
          <label class="field" style="flex:1;min-width:200px"><span>Buscar</span><input type="search" data-filter="q" value="${esc(f.q)}" placeholder="Texto do prompt, chave ou id do evento"></label>
        </div>
        <div id="results" aria-live="polite">${resultsHtml()}</div>
      </section>`;
  };

  const drawerHtml = (e) => `
    <div class="drawer-head">
      <div><h2 id="drawer-title">Evento ${esc(e.id)}</h2><p>${fullFmt.format(e.ts)} (Brasília)</p></div>
      <button class="btn btn-quiet" type="button" data-act="close-drawer">Fechar</button>
    </div>
    <div class="drawer-body">
      <dl class="dl">
        <dt>Ação</dt><dd>${pill(e.action)}</dd>
        <dt>Regra</dt><dd>${esc(e.rule.label)} <span class="dim mono">${e.rule.id}</span></dd>
        <dt>Entidades</dt><dd>${e.entities.map(tag).join("")}</dd>
        <dt>Time</dt><dd>${esc(e.team)}</dd>
        <dt>Chave</dt><dd>${esc(e.key)}</dd>
        <dt>Modelo pedido</dt><dd>${esc(e.requested)}</dd>
        <dt>Destino</dt><dd>${e.dest ? `<strong>${esc(e.dest)}</strong>` : e.action === "bloqueado" ? "Nada foi enviado" : esc(e.requested)}</dd>
        <dt>Política</dt><dd><a href="#/roteamento?p=${e.policy}">${e.policy}</a></dd>
        <dt>Tempo do guardrail</dt><dd>${e.latency} ms</dd>
      </dl>
      <div>
        <h3 style="font-size:14px;margin-bottom:8px">Prompt mascarado</h3>
        <div class="prompt-box">${maskedPrompt(e.prompt)}</div>
      </div>
      <div>
        <button class="btn" type="button" disabled>Ver original</button>
        <p class="note" style="margin-top:8px">Exigiria o papel Auditor e deixaria registro de auditoria. A política de guarda do texto original ainda não foi decidida e este protótipo não guarda nenhum prompt real.</p>
      </div>
    </div>`;

  const openDrawer = (id, opener) => {
    const e = NG.events.find((x) => x.id === id);
    if (!e) return;
    state.openId = id;
    state.opener = opener || null;
    drawer.innerHTML = drawerHtml(e);
    drawer.hidden = false;
    drawer.classList.remove("is-opening");
    void drawer.offsetWidth;
    drawer.classList.add("is-opening");
    document.querySelectorAll("tr[data-id]").forEach((tr) => tr.classList.toggle("is-open", tr.dataset.id === id));
    drawer.querySelector('[data-act="close-drawer"]').focus();
  };

  const closeDrawer = () => {
    if (drawer.hidden) return;
    drawer.hidden = true;
    document.querySelectorAll("tr.is-open").forEach((tr) => tr.classList.remove("is-open"));
    const back = state.opener;
    state.openId = null;
    state.opener = null;
    if (back && document.contains(back)) back.focus();
  };

  const viewRouting = (params) => {
    const highlight = params.get("p");
    const rows = state.policies
      .map(
        (p) => `<tr ${p.id === highlight ? 'class="is-open"' : ""}>
          <td><strong class="mono">${p.id}</strong><br><span class="dim">${esc(p.scope)}: ${esc(p.target)}</span></td>
          <td>${p.detect.map(tag).join("")}</td>
          <td>${p.action === "Bloquear" ? pill("bloqueado") : p.action === "Rotear" ? pill("roteado") : pill("mascarado")}</td>
          <td class="nowrap">${p.dest === "—" ? '<span class="dim">—</span>' : `<strong>${esc(p.dest)}</strong>`}</td>
          <td>${p.fallback === "—" ? '<span class="dim">—</span>' : esc(p.fallback)}</td>
          <td class="mono">${esc(p.inherits)}</td>
        </tr>`,
      )
      .join("");
    const approved = NG.MODELS.filter((m) => m.sensitive);
    const entityChecks = NG.entityOptions
      .map((o) => `<label class="check"><input type="checkbox" name="detect" value="${esc(o)}"> ${esc(o)}</label>`)
      .join("");
    return `
      <div class="page-head">
        <div>
          <h1>Política de roteamento</h1>
          <p>Define o que o gateway faz quando detecta dado sensível e para qual provedor aprovado a chamada segue. A política mais específica vence: chave, depois time, depois organização.</p>
        </div>
      </div>
      <div class="split">
        <section class="panel" aria-labelledby="h-pol">
          <div class="panel-head"><h2 id="h-pol">Políticas ativas</h2><p id="pol-count">${state.policies.length} políticas</p></div>
          <div class="panel-body">
            <div class="table-wrap"><table class="tbl">
              <caption class="sr-only">Políticas de DLP</caption>
              <thead><tr><th>Política</th><th>Detecta</th><th>Ação</th><th>Destino aprovado</th><th>Se o destino falhar</th><th>Herda de</th></tr></thead>
              <tbody id="pol-body">${rows}</tbody>
            </table></div>
          </div>
        </section>
        <section class="panel" aria-labelledby="h-new">
          <div class="panel-head"><h2 id="h-new">Nova política</h2></div>
          <div class="panel-body">
            <form id="policy-form" class="form-grid" novalidate>
              <label class="field"><span>Escopo</span>
                <select name="scope"><option>Organização</option><option selected>Time</option><option>Chave</option></select></label>
              <label class="field"><span>Alvo</span><select name="target"></select></label>
              <fieldset class="field"><legend>Detectar</legend><div class="checks">${entityChecks}</div></fieldset>
              <fieldset class="field"><legend>Quando detectar</legend>
                <div class="radios">
                  <label class="check"><input type="radio" name="action" value="Bloquear" checked> Bloquear</label>
                  <label class="check"><input type="radio" name="action" value="Rotear"> Rotear</label>
                  <label class="check"><input type="radio" name="action" value="Mascarar"> Mascarar</label>
                </div>
              </fieldset>
              <label class="field"><span>Destino aprovado para dado sensível</span>
                <select name="dest" disabled>${approved.map((m) => `<option>${esc(m.alias)}</option>`).join("")}</select></label>
              <label class="field"><span>Se o destino estiver indisponível</span>
                <select name="fallback" disabled><option>Bloquear</option><option>Tentar outro destino aprovado</option></select></label>
              <p class="note">Só aparecem modelos marcados como aprovados para dado sensível. Meta do produto: depois da detecção, o prompt original não segue ao provedor original. Este protótipo não impõe isso.</p>
              <div class="inherit" id="inherit"></div>
              <p class="note" id="form-error" role="alert" style="color:var(--danger-ink)" hidden></p>
              <button class="btn btn-primary" type="submit">Salvar política</button>
            </form>
          </div>
        </section>
      </div>`;
  };

  const syncPolicyForm = () => {
    const form = document.getElementById("policy-form");
    if (!form) return;
    const scope = form.scope.value;
    const targets = scope === "Organização" ? ["Org demo (todos os times)"] : scope === "Time" ? NG.TEAMS.map((t) => t.name) : NG.KEYS.map((k) => k.alias);
    const current = form.target.value;
    form.target.innerHTML = targets.map((t) => `<option ${t === current ? "selected" : ""}>${esc(t)}</option>`).join("");
    const route = form.action.value === "Rotear";
    form.dest.disabled = !route;
    form.fallback.disabled = !route;
    const parent = scope === "Organização" ? null : scope === "Time" ? "POL-ORG-01" : (NG.TEAMS.find((t) => t.name === (NG.KEYS.find((k) => k.alias === form.target.value) || {}).team) || {}).policy;
    document.getElementById("inherit").innerHTML = parent ? `Herda de <b>${esc(parent)}</b> e substitui o que definir aqui.` : "Política raiz da organização. Não herda de nenhuma outra.";
  };

  const submitPolicy = (form) => {
    const detect = [...form.querySelectorAll('input[name="detect"]:checked')].map((i) => i.value);
    const error = document.getElementById("form-error");
    if (!detect.length) {
      error.textContent = "Escolha ao menos um tipo de dado para detectar.";
      error.hidden = false;
      return;
    }
    error.hidden = true;
    const action = form.action.value;
    const scope = form.scope.value;
    const prefix = scope === "Organização" ? "ORG" : scope === "Time" ? "TIME" : "CHAVE";
    const policy = {
      id: `POL-${prefix}-${pad(state.policies.length + 1)}`,
      scope,
      target: form.target.value,
      detect,
      action,
      dest: action === "Rotear" ? form.dest.value : "—",
      fallback: action === "Rotear" ? form.fallback.value : "—",
      inherits: scope === "Organização" ? "—" : scope === "Time" ? "POL-ORG-01" : "POL-TIME-03",
      status: "Ativa",
    };
    state.policies = [...state.policies, policy];
    const body = document.getElementById("pol-body");
    body.insertAdjacentHTML(
      "beforeend",
      `<tr class="is-open"><td><strong class="mono">${policy.id}</strong><br><span class="dim">${esc(policy.scope)}: ${esc(policy.target)}</span></td><td>${policy.detect.map(tag).join("")}</td><td>${action === "Bloquear" ? pill("bloqueado") : action === "Rotear" ? pill("roteado") : pill("mascarado")}</td><td>${policy.dest === "—" ? '<span class="dim">—</span>' : `<strong>${esc(policy.dest)}</strong>`}</td><td>${policy.fallback === "—" ? '<span class="dim">—</span>' : esc(policy.fallback)}</td><td class="mono">${esc(policy.inherits)}</td></tr>`,
    );
    document.getElementById("pol-count").textContent = `${state.policies.length} políticas`;
    toast(`Política ${policy.id} adicionada só nesta página. O protótipo não grava nada.`);
  };

  const viewKeys = () => `
    <div class="page-head"><div><h1>Chaves virtuais</h1><p>Chaves de acesso ao gateway, com o time dono e a política de DLP que vale para cada uma.</p></div></div>
    <section class="panel"><div class="panel-body"><div class="table-wrap"><table class="tbl tbl--compact">
      <caption class="sr-only">Chaves virtuais</caption>
      <thead><tr><th>Alias</th><th>Chave</th><th>Time</th><th class="num">Gasto no mês</th><th class="num">Orçamento</th><th>Última atividade</th><th>Política de DLP</th></tr></thead>
      <tbody>${NG.KEYS.map((k) => `<tr>
        <td><strong>${esc(k.alias)}</strong></td><td class="mono dim">••••${k.tail}</td><td>${esc(k.team)}</td>
        <td class="num">${usd(k.spend)}</td><td class="num">${usd(k.budget)}</td><td>${esc(k.last)}</td>
        <td><a href="#/roteamento?p=${k.policy || (NG.TEAMS.find((t) => t.name === k.team) || {}).policy}">${k.policy || (NG.TEAMS.find((t) => t.name === k.team) || {}).policy}</a></td>
      </tr>`).join("")}</tbody></table></div></div></section>`;

  const viewTeams = () => `
    <div class="page-head"><div><h1>Times</h1><p>Times com orçamento, modelos liberados e a política de DLP herdada ou própria.</p></div></div>
    <section class="panel"><div class="panel-body"><div class="table-wrap"><table class="tbl tbl--compact">
      <caption class="sr-only">Times</caption>
      <thead><tr><th>Time</th><th class="num">Membros</th><th class="num">Chaves</th><th class="num">Orçamento mensal</th><th>Modelos liberados</th><th>Política de DLP</th></tr></thead>
      <tbody>${NG.TEAMS.map((t) => `<tr>
        <td><strong>${esc(t.name)}</strong></td><td class="num">${t.members}</td><td class="num">${NG.KEYS.filter((k) => k.team === t.name).length}</td>
        <td class="num">${usd(t.budget)}</td><td>${t.models.map(tag).join("")}</td>
        <td><a href="#/roteamento?p=${t.policy}">${t.policy}</a></td>
      </tr>`).join("")}</tbody></table></div></div></section>`;

  const viewModels = () => `
    <div class="page-head"><div><h1>Modelos</h1><p>Modelos publicados no gateway. A coluna de dado sensível indica quais podem receber chamadas roteadas por DLP.</p></div></div>
    <section class="panel"><div class="panel-body"><div class="table-wrap"><table class="tbl tbl--compact">
      <caption class="sr-only">Modelos</caption>
      <thead><tr><th>Alias</th><th>Provedor</th><th>Tipo</th><th>Região</th><th>Saúde</th><th>Aprovado para dado sensível</th><th class="num">Requisições em 24 h</th><th class="num">Latência p50</th></tr></thead>
      <tbody>${NG.MODELS.map((m) => `<tr>
        <td><strong>${esc(m.alias)}</strong></td><td>${esc(m.provider)}</td><td>${esc(m.kind)}</td><td>${esc(m.region)}</td>
        <td><span class="pill ${m.health === "Saudável" ? "pill--ok" : "pill--warn"}">${m.health}</span></td>
        <td><span class="pill ${m.sensitive ? "pill--ok" : "pill--off"}">${m.sensitive ? "Sim" : "Não"}</span></td>
        <td class="num">${num(m.requests)}</td><td class="num">${num(m.p50)} ms</td>
      </tr>`).join("")}</tbody></table></div></div></section>`;

  let toastTimer = 0;
  const toast = (message) => {
    toastEl.textContent = message;
    toastEl.classList.add("is-on");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove("is-on"), 4200);
  };

  const applyEventParams = (params) => {
    const f = state.filters;
    const actions = params.get("a");
    f.actions = actions ? new Set(actions.split(",").filter((a) => ACTIONS.includes(a))) : new Set(ACTIONS);
    f.team = params.get("team") || "";
    f.rule = params.get("rule") || "";
    f.q = params.get("q") || "";
    const b = params.get("b");
    f.bucket = b === null || b === "" ? null : Number(b);
  };

  const syncEventHash = () => {
    const f = state.filters;
    const p = new URLSearchParams();
    if (f.actions.size !== ACTIONS.length) p.set("a", [...f.actions].join(","));
    if (f.team) p.set("team", f.team);
    if (f.rule) p.set("rule", f.rule);
    if (f.q) p.set("q", f.q);
    if (f.bucket !== null) p.set("b", String(f.bucket));
    const query = p.toString();
    history.replaceState(null, "", `#/eventos${query ? `?${query}` : ""}`);
  };

  const paintResults = () => {
    const box = document.getElementById("results");
    if (!box) return;
    box.innerHTML = resultsHtml();
    if (state.openId) document.querySelector(`tr[data-id="${state.openId}"]`)?.classList.add("is-open");
  };

  const centerPeak = () => {
    const wrap = document.querySelector(".ribbon-wrap");
    const bar = wrap && wrap.querySelector(".bar.is-active");
    if (!bar || wrap.scrollWidth <= wrap.clientWidth) return;
    const offset = bar.getBoundingClientRect().left - wrap.getBoundingClientRect().left + wrap.scrollLeft;
    wrap.scrollLeft = offset - wrap.clientWidth / 2;
  };

  let firstRender = true;
  const render = () => {
    const { route, params } = parseHash();
    document.querySelectorAll(".tab").forEach((a) => {
      if (a.dataset.route === route) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
    if (route !== "eventos") closeDrawer();
    if (route === "eventos") applyEventParams(params);
    const view = { "visao-geral": viewOverview, eventos: viewEvents, roteamento: () => viewRouting(params), chaves: viewKeys, times: viewTeams, modelos: viewModels }[route];
    main.innerHTML = view();
    document.title = `${ROUTES.find((r) => r.id === route).label} | NetGuard (PoC CM-68, dados sintéticos)`;
    if (route === "roteamento") syncPolicyForm();
    if (route === "visao-geral") centerPeak();
    if (!firstRender) {
      window.scrollTo(0, 0);
      main.focus({ preventScroll: true });
    }
    firstRender = false;
  };

  const exportCsv = () => {
    const rows = filteredEvents();
    const header = ["hora", "acao", "regra", "time", "chave", "modelo_pedido", "destino", "prompt_mascarado"];
    const lines = rows.map((e) => [fullFmt.format(e.ts), e.action, e.rule.id, e.team, e.key, e.requested, e.dest || "", e.prompt].map((c) => `"${String(c).replace(/"/g, '""')}"`).join(","));
    const blob = new Blob([[header.join(","), ...lines].join("\n")], { type: "text/csv;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "eventos-dlp-sinteticos.csv";
    a.click();
    URL.revokeObjectURL(a.href);
  };

  document.addEventListener("click", (ev) => {
    const el = ev.target.closest("[data-act],[data-open],[data-sort],[data-chip]");
    if (!el) return;
    if (el.dataset.open) return openDrawer(el.dataset.open, el);
    if (el.dataset.sort) {
      const key = el.dataset.sort;
      state.sort = { key, dir: state.sort.key === key ? -state.sort.dir : key === "ts" ? -1 : 1 };
      paintResults();
      return document.querySelector(`[data-sort="${key}"]`)?.focus();
    }
    if (el.dataset.chip) {
      const a = el.dataset.chip;
      if (state.filters.actions.has(a)) state.filters.actions.delete(a);
      else state.filters.actions.add(a);
      el.setAttribute("aria-pressed", String(state.filters.actions.has(a)));
      syncEventHash();
      return paintResults();
    }
    const act = el.dataset.act;
    if (act === "close-drawer") return closeDrawer();
    if (act === "peak") location.hash = `#/eventos?b=${el.dataset.bucket}`;
    if (act === "export") exportCsv();
    if (act === "clear") {
      state.filters = { actions: new Set(ACTIONS), team: "", rule: "", q: "", bucket: null };
      syncEventHash();
      render();
    }
  });

  document.addEventListener("input", (ev) => {
    const el = ev.target;
    if (el.matches('[data-filter="q"]')) {
      state.filters.q = el.value;
      syncEventHash();
      paintResults();
    }
  });

  document.addEventListener("change", (ev) => {
    const el = ev.target;
    if (el.matches("[data-scope]")) {
      state.scope = el.value;
      render();
      return document.querySelector("[data-scope]")?.focus();
    }
    if (el.matches('[data-filter="team"],[data-filter="rule"]')) {
      state.filters[el.dataset.filter] = el.value;
      syncEventHash();
      paintResults();
    }
    if (el.closest("#policy-form")) syncPolicyForm();
  });

  document.addEventListener("submit", (ev) => {
    if (ev.target.id !== "policy-form") return;
    ev.preventDefault();
    submitPolicy(ev.target);
  });

  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") closeDrawer();
  });

  const showBar = (ev) => {
    const bar = ev.target.closest && ev.target.closest(".bar");
    if (!bar || !state.ribbon) return;
    document.querySelectorAll(".bar.is-active").forEach((b) => b.classList.remove("is-active"));
    bar.classList.add("is-active");
    document.getElementById("readout").innerHTML = readoutHtml(state.ribbon.series[Number(bar.dataset.i)]);
  };
  document.addEventListener("mouseover", showBar);
  document.addEventListener("focusin", showBar);

  document.getElementById("tabs").innerHTML = ROUTES.map((r) => `<a class="tab" data-route="${r.id}" href="#/${r.id}">${r.label}</a>`).join("");
  window.addEventListener("hashchange", render);
  render();
})();
