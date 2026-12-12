(() => {
  "use strict";

  const NOW = new Date("2026-12-12T19:42:00-03:00");
  const HOUR = 3600000;
  const TZ = "America/Sao_Paulo";

  let seed = 20261212;
  const rnd = () => {
    seed = (seed * 1664525 + 1013904223) % 4294967296;
    return seed / 4294967296;
  };
  const pick = (list) => list[Math.floor(rnd() * list.length)];
  const hourFmt = new Intl.DateTimeFormat("pt-BR", { hour: "2-digit", hourCycle: "h23", timeZone: TZ });
  const localHour = (date) => Number(hourFmt.format(date));

  const RULES = {
    CPF: { id: "DLP-CPF-001", label: "CPF", entity: "CPF" },
    Cartão: { id: "DLP-CARD-002", label: "Cartão de pagamento", entity: "Cartão" },
    Credencial: { id: "DLP-CRED-003", label: "Credencial de API", entity: "Credencial" },
    "E-mail": { id: "DLP-MAIL-004", label: "E-mail pessoal", entity: "E-mail" },
    CNPJ: { id: "DLP-CNPJ-005", label: "CNPJ de cliente", entity: "CNPJ" },
    Saúde: { id: "DLP-SAUDE-006", label: "Dado de saúde (CID)", entity: "Saúde" },
    Código: { id: "DLP-CODE-007", label: "Código-fonte interno", entity: "Código" },
  };

  const PROMPTS = {
    CPF: [
      "Resuma o histórico de atendimento do cliente [CPF] e proponha um texto de resposta sobre a renegociação.",
      "Confira se o titular [CPF] possui pendências e liste os contratos ativos.",
      "Preencha o cadastro para [CPF], nascido em [DATA], com endereço [ENDEREÇO].",
    ],
    Cartão: [
      "Explique por que a cobrança no cartão [CARTÃO] foi recusada duas vezes esta semana.",
      "Reconcilie o lançamento do cartão [CARTÃO] com a fatura de novembro.",
    ],
    Credencial: [
      "Esta chamada retorna 401. A chave usada é [CREDENCIAL]. O que está errado na requisição?",
      "Revise este arquivo de ambiente: DB_PASSWORD=[CREDENCIAL] e REDIS_URL=[CREDENCIAL].",
    ],
    "E-mail": [
      "Escreva uma resposta para [E-MAIL] explicando o prazo de reembolso e os próximos passos.",
    ],
    CNPJ: [
      "Monte uma análise de risco do fornecedor [CNPJ] com base nas notas fiscais do último trimestre.",
    ],
    Saúde: [
      "Resuma o atestado do colaborador com CID [CID] e sugira o texto para o gestor imediato.",
    ],
    Código: [
      "Refatore esta função do módulo de precificação interno e adicione testes: [CÓDIGO]",
    ],
  };

  const TEAMS = [
    { name: "Financeiro", weight: 3, members: 24, budget: 1800, rules: ["Cartão", "CNPJ", "CPF"], action: "roteado", policy: "POL-TIME-03", models: ["chat-externo-a", "chat-externo-b"] },
    { name: "Jurídico", weight: 1, members: 11, budget: 900, rules: ["CPF", "Cartão"], action: "bloqueado", policy: "POL-ORG-01", models: ["chat-externo-b"] },
    { name: "Atendimento", weight: 3, members: 58, budget: 2400, rules: ["CPF", "E-mail", "CNPJ"], action: "roteado", policy: "POL-TIME-02", models: ["chat-externo-a"] },
    { name: "Engenharia", weight: 2, members: 76, budget: 4200, rules: ["Credencial", "Código"], action: "bloqueado", policy: "POL-TIME-04", models: ["chat-externo-a", "chat-externo-b"] },
    { name: "RH", weight: 1, members: 9, budget: 600, rules: ["Saúde", "CPF"], action: "mascarado", policy: "POL-TIME-05", models: ["chat-externo-a"] },
    { name: "Dados", weight: 1, members: 18, budget: 1500, rules: ["CPF", "Credencial"], action: "bloqueado", policy: "POL-ORG-01", models: ["chat-externo-a", "chat-externo-b"] },
  ];

  const KEYS = [
    { alias: "fin-conciliacao-prod", tail: "a91f", team: "Financeiro", spend: 412.8, budget: 700, last: "há 3 min", policy: "POL-CHAVE-06" },
    { alias: "fin-relatorios", tail: "07c2", team: "Financeiro", spend: 188.4, budget: 500, last: "há 12 min", policy: null },
    { alias: "juridico-contratos", tail: "5be0", team: "Jurídico", spend: 96.1, budget: 400, last: "há 1 h", policy: null },
    { alias: "atend-copiloto", tail: "c3d8", team: "Atendimento", spend: 1204.7, budget: 1800, last: "há 1 min", policy: null },
    { alias: "atend-resumos", tail: "2e47", team: "Atendimento", spend: 311.2, budget: 600, last: "há 6 min", policy: null },
    { alias: "eng-assistente-ide", tail: "f610", team: "Engenharia", spend: 1873.9, budget: 3000, last: "há 2 min", policy: null },
    { alias: "eng-revisao-pr", tail: "8a35", team: "Engenharia", spend: 642.3, budget: 1200, last: "há 9 min", policy: null },
    { alias: "rh-triagem", tail: "d902", team: "RH", spend: 74.6, budget: 300, last: "há 2 h", policy: null },
    { alias: "dados-notebooks", tail: "1b6c", team: "Dados", spend: 530.0, budget: 1000, last: "há 14 min", policy: null },
  ];

  const MODELS = [
    { alias: "chat-externo-a", provider: "Provedor externo A", kind: "Externo", region: "EUA", health: "Saudável", sensitive: false, requests: 9210, p50: 840 },
    { alias: "chat-externo-b", provider: "Provedor externo B", kind: "Externo", region: "EUA", health: "Degradado", sensitive: false, requests: 6442, p50: 1310 },
    { alias: "llama-interno", provider: "Cluster próprio", kind: "On-premises", region: "São Paulo", health: "Saudável", sensitive: true, requests: 1384, p50: 690 },
    { alias: "modelo-privado-br", provider: "Nuvem privada", kind: "Nuvem privada", region: "Brasil", health: "Saudável", sensitive: true, requests: 402, p50: 760 },
  ];

  const POLICIES = [
    { id: "POL-ORG-01", scope: "Organização", target: "Org demo (todos os times)", detect: ["CPF", "Cartão", "Credencial"], action: "Bloquear", dest: "—", fallback: "—", inherits: "—", status: "Ativa" },
    { id: "POL-TIME-02", scope: "Time", target: "Atendimento", detect: ["CPF", "E-mail", "CNPJ"], action: "Rotear", dest: "llama-interno", fallback: "Bloquear", inherits: "POL-ORG-01", status: "Ativa" },
    { id: "POL-TIME-03", scope: "Time", target: "Financeiro", detect: ["Cartão", "CNPJ", "CPF"], action: "Rotear", dest: "llama-interno", fallback: "Bloquear", inherits: "POL-ORG-01", status: "Ativa" },
    { id: "POL-TIME-04", scope: "Time", target: "Engenharia", detect: ["Credencial", "Código"], action: "Bloquear", dest: "—", fallback: "—", inherits: "POL-ORG-01", status: "Ativa" },
    { id: "POL-TIME-05", scope: "Time", target: "RH", detect: ["Saúde", "CPF"], action: "Mascarar", dest: "—", fallback: "—", inherits: "POL-ORG-01", status: "Ativa" },
    { id: "POL-CHAVE-06", scope: "Chave", target: "fin-conciliacao-prod", detect: ["Cartão"], action: "Rotear", dest: "modelo-privado-br", fallback: "Bloquear", inherits: "POL-TIME-03", status: "Ativa" },
  ];

  const policyById = Object.fromEntries(POLICIES.map((p) => [p.id, p]));
  const teamByName = Object.fromEntries(TEAMS.map((t) => [t.name, t]));
  const keysByTeam = (name) => KEYS.filter((k) => k.team === name);

  const weightedTeam = () => {
    const total = TEAMS.reduce((sum, t) => sum + t.weight, 0);
    let cursor = rnd() * total;
    return TEAMS.find((t) => (cursor -= t.weight) < 0) || TEAMS[0];
  };

  const CURVE = [2, 1, 1, 1, 1, 2, 3, 6, 12, 20, 24, 26, 22, 18, 24, 26, 22, 18, 12, 8, 6, 5, 4, 3];
  const SPIKE_HOUR = 14;
  const firstBucket = Math.floor((NOW.getTime() - 23 * HOUR) / HOUR) * HOUR;
  const buckets = Array.from({ length: 24 }, (_, i) => {
    const start = new Date(firstBucket + i * HOUR);
    return { index: i, start, hour: localHour(start) };
  });

  const tokensOf = (text) => [...new Set([...text.matchAll(/\[([^\]]+)\]/g)].map((m) => m[1]))];
  const hex = () => Math.floor(rnd() * 0xffffff).toString(16).padStart(6, "0");

  const events = buckets
    .flatMap((bucket) => {
      const isCurrent = bucket.index === 23;
      const spike = bucket.hour === SPIKE_HOUR;
      const base = Math.round(CURVE[bucket.hour] * (0.85 + rnd() * 0.3) * (isCurrent ? 0.7 : 1));
      const count = base + (spike ? 36 : 0);
      return Array.from({ length: count }, () => {
        const team = spike && rnd() < 0.7 ? teamByName.Atendimento : weightedTeam();
        const ruleKey = spike && team.name === "Atendimento" && rnd() < 0.8 ? "CPF" : pick(team.rules);
        const key = pick(keysByTeam(team.name));
        const policy = policyById[key.policy || team.policy];
        const window = isCurrent ? 42 * 60000 : HOUR;
        const prompt = pick(PROMPTS[ruleKey]);
        return {
          id: `evt_${hex()}`,
          ts: new Date(bucket.start.getTime() + Math.floor(rnd() * window)),
          bucket: bucket.index,
          team: team.name,
          key: key.alias,
          rule: RULES[ruleKey],
          action: team.action,
          requested: pick(team.models),
          dest: team.action === "roteado" ? policy.dest : null,
          policy: policy.id,
          latency: Math.round(8 + rnd() * rnd() * 90),
          prompt,
          entities: tokensOf(prompt),
        };
      });
    })
    .sort((a, b) => b.ts - a.ts);

  const detectionRate = Object.fromEntries(TEAMS.map((t) => [t.name, 0.02 + rnd() * 0.035]));

  window.NG = {
    NOW,
    TZ,
    HOUR,
    RULES,
    TEAMS,
    KEYS,
    MODELS,
    POLICIES,
    buckets,
    events,
    detectionRate,
    spikeHour: SPIKE_HOUR,
    entityOptions: Object.keys(RULES),
  };
})();
