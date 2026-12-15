# Feature map do NetGuard

Fonte de verdade das features que o NetGuard acrescenta ao LiteLLM. Todo PR que cria, muda ou remove uma feature atualiza este arquivo no mesmo PR. O check `feature-map` cobra isso.

Cada feature lista os caminhos que são dela (`Próprios`) e os arquivos do LiteLLM que ela altera (`Contato com o upstream`). Um sync com o upstream que mexe num arquivo de contato precisa revalidar a feature dona dele. Caminhos aceitam glob (`**` e `*`).

## F1 Tema Netcenter Cyber

- **O quê:** identidade visual da vertente Cyber da Netcenter no dashboard: tokens de cor, fontes Barlow e Sora, logos, menu e topbar, paleta dos gráficos.
- **Card:** M1 (CM-65 a CM-72).
- **Próprios:**
  - `litellm/ui/litellm-dashboard/src/app/fonts/**`
  - `tests/e2e/ui/tests/navigation/visualIdentity.spec.ts`
- **Contato com o upstream:**
  - `litellm/ui/litellm-dashboard/src/app/globals.css`
  - `litellm/ui/litellm-dashboard/src/app/layout.tsx`
  - `litellm/ui/litellm-dashboard/src/components/shared/charts/colors.ts`
  - `litellm/ui/litellm-dashboard/src/components/LeftNav.tsx`
  - `litellm/ui/litellm-dashboard/public/**`
  - `litellm/proxy/logo*.png`
  - componentes que trocaram cor fixa por token do tema (`text-primary`, `var(--chart-N)`):
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/access-groups/_components/AccessGroupsTableColumns.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/cost-tracking/_components/pricing_calculator/multi_cost_results.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/guardrails-monitor/_components/GuardrailsOverview.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/guardrails/_components/custom_code/CustomCodeModal.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/mcp-servers/_components/mcp_connect.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/organizations/_components/OrganizationsPanel.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/playground/components/chat_ui/ChatUI.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/playground/components/chat_ui/CodeInterpreterTool.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/playground/components/complianceUI/ComplianceUI.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/playground/components/systemOneUI/ValidationFeedback.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/policies/_components/policy_templates.test.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/policies/_components/policy_templates.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/projects/_components/ProjectsPage.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/usage/_components/components/EndpointUsage/components/EndpointUsageBarChart.test.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/usage/_components/components/EndpointUsage/components/EndpointUsageBarChart.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/usage/_components/components/EndpointUsage/components/EndpointUsageTable.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/usage/_components/components/EntityUsage/EntityUsage.test.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/usage/_components/components/EntityUsage/EntityUsage.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/usage/_components/components/EntityUsage/SpendByProvider.test.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/usage/_components/components/EntityUsage/TopModelView.test.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/usage/_components/components/EntityUsage/TopModelView.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/usage/_components/components/ProviderCostReconciliation/ReconciliationChart.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/usage/_components/components/UsagePageView.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/usage/_components/components/overview/UsageStatStrip.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/usage/_components/components/overview/overviewData.test.ts`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/usage/_components/components/overview/overviewData.ts`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/usage/_components/components/promptCaching/ModelBarChart.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/usage/_components/components/promptCaching/ModelDiagnosticDialog.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/usage/_components/components/promptCaching/PromptCachingKpiStrip.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/usage/_components/components/promptCaching/PromptCachingTab.tsx`
    - `litellm/ui/litellm-dashboard/src/app/(dashboard)/users/_components/view_users/UsersTableColumns.tsx`
    - `litellm/ui/litellm-dashboard/src/app/layout.integration.test.tsx`
    - `litellm/ui/litellm-dashboard/src/components/ControlPlanePage.tsx`
    - `litellm/ui/litellm-dashboard/src/components/DashboardHeader.tsx`
    - `litellm/ui/litellm-dashboard/src/components/ModelDeprecationAlerts/DeprecationModel.tsx`
    - `litellm/ui/litellm-dashboard/src/components/Navbar/NotificationsBell/NotificationsBell.tsx`
    - `litellm/ui/litellm-dashboard/src/components/Settings/RouterSettings/Fallbacks/AddFallbacksModal.tsx`
    - `litellm/ui/litellm-dashboard/src/components/Settings/RouterSettings/Fallbacks/FallbackGroupConfig.tsx`
    - `litellm/ui/litellm-dashboard/src/components/TeamsPage/teamTableColumns.tsx`
    - `litellm/ui/litellm-dashboard/src/components/UsagePage/components/EntityUsage/TopKeyView.test.tsx`
    - `litellm/ui/litellm-dashboard/src/components/UsagePage/components/EntityUsage/TopKeyView.tsx`
    - `litellm/ui/litellm-dashboard/src/components/UsagePage/components/KeyActivityPanel.tsx`
    - `litellm/ui/litellm-dashboard/src/components/UsagePage/components/KeyModelUsageView.test.tsx`
    - `litellm/ui/litellm-dashboard/src/components/UsagePage/components/KeyModelUsageView.tsx`
    - `litellm/ui/litellm-dashboard/src/components/UsagePage/components/TopUsersView.tsx`
    - `litellm/ui/litellm-dashboard/src/components/Wrapped/Wrapped.tsx`
    - `litellm/ui/litellm-dashboard/src/components/activity_metrics.test.tsx`
    - `litellm/ui/litellm-dashboard/src/components/activity_metrics.tsx`
    - `litellm/ui/litellm-dashboard/src/components/add_model/AutoRouterAvailability.tsx`
    - `litellm/ui/litellm-dashboard/src/components/add_model/AutoRouterClassifierTabs.tsx`
    - `litellm/ui/litellm-dashboard/src/components/add_model/ClassifierReasoningEffortSelect.tsx`
    - `litellm/ui/litellm-dashboard/src/components/ai-elements/tool.tsx`
    - `litellm/ui/litellm-dashboard/src/components/lens/GatewayFlow.tsx`
    - `litellm/ui/litellm-dashboard/src/components/lens/GatewayLensSettings.tsx`
    - `litellm/ui/litellm-dashboard/src/components/lens/LensIntroduction.tsx`
    - `litellm/ui/litellm-dashboard/src/components/logs/detail/sections/EvalViewer/EvalViewer.tsx`
    - `litellm/ui/litellm-dashboard/src/components/logs/detail/sections/GuardrailViewer/CompliancePanel.tsx`
    - `litellm/ui/litellm-dashboard/src/components/logs/detail/sections/GuardrailViewer/GuardrailViewer.tsx`
    - `litellm/ui/litellm-dashboard/src/components/mcp_server_management/MCPToolPermissions.tsx`
    - `litellm/ui/litellm-dashboard/src/components/mcp_tools/ByokCredentialModal.tsx`
    - `litellm/ui/litellm-dashboard/src/components/model_dashboard/HealthChecksTableColumns.tsx`
    - `litellm/ui/litellm-dashboard/src/components/moyai/MoyaiLanding.tsx`
    - `litellm/ui/litellm-dashboard/src/components/shared/advanced_date_picker.tsx`
    - `litellm/ui/litellm-dashboard/src/components/shared/charts/StackedUsageChart.tsx`
    - `litellm/ui/litellm-dashboard/src/components/shared/charts/bar_chart.test.tsx`
    - `litellm/ui/litellm-dashboard/src/components/shared/charts/line_chart.test.tsx`
    - `litellm/ui/litellm-dashboard/src/components/shared/dotField/DotField.tsx`
    - `litellm/ui/litellm-dashboard/src/components/shared/dotField/dots.ts`
    - `litellm/ui/litellm-dashboard/src/components/shared/timeline/Timeline.tsx`
    - `litellm/ui/litellm-dashboard/src/components/ui/tabs.tsx`
- **Rotas:** nenhuma.
- **Dados:** nenhum.
- **Testes:** `visualIdentity.spec.ts`, `layout.integration.test.tsx`, testes de `shared/charts`.
- **Regra para quem muda:** cor nova entra como token do tema, nunca como hex fixo.

## F2 Roteamento por DLP

- **O quê:** quando o content filter acha dado sensível, aplica MASK antes de qualquer ROUTE e reroteia a cópia mascarada para o provedor escolhido. Funciona sem `session_id` e em `during_call`.
- **Card:** M2 (CM-73 a CM-83).
- **Próprios:** nenhum arquivo novo. A feature vive dentro de arquivos do LiteLLM.
- **Contato com o upstream:**
  - `litellm/integrations/custom_guardrail.py` (`rerouting_after`, `_deferred_reroutes`)
  - `litellm/proxy/guardrails/guardrail_hooks/litellm_content_filter/content_filter.py`
  - `litellm/proxy/guardrails/guardrail_hooks/litellm_content_filter/__init__.py`
  - `litellm/proxy/guardrails/guardrail_hooks/unified_guardrail/unified_guardrail.py`
  - `litellm/types/guardrails.py`
  - `litellm/exceptions.py` (`session_id` opcional)
- **Rotas:** as rotas de LLM que passam pelo `unified_guardrail`, onde `rerouting_after` é chamado.
- **Dados:** grava eventos pela F3.
- **Testes:**
  - `tests/unit/proxy/hooks/test_sensitive_data_routing.py`
  - `tests/unit/proxy/guardrails/guardrail_hooks/litellm_content_filter/test_content_filter.py`
- **Regra para quem muda:** o prompt bruto nunca sai da requisição. MASK sempre antes de ROUTE.

## F3 Persistência de eventos DLP

- **O quê:** cada bloqueio ou reroute gera uma linha (ação `block` ou `route`) em `LiteLLM_DLPEventLogs` com hora, ação, regra, team e prompt mascarado.
- **Card:** M2.
- **Próprios:**
  - `litellm/proxy/guardrails/dlp_event_log.py`
  - `litellm/proxy-extras/litellm_proxy_extras/migrations/20261213000000_dlp_event_logs/**`
  - `tests/unit/proxy/guardrails/test_dlp_event_log.py`
- **Contato com o upstream:**
  - `litellm/schema.prisma` (as três cópias do schema têm de ficar iguais)
  - `litellm/proxy/schema.prisma`
  - `litellm/proxy-extras/litellm_proxy_extras/schema.prisma`
  - `litellm/proxy/utils.py` (escrita do evento)
  - `litellm/repositories/table_repositories.py`
  - `litellm/integrations/otel/model/spans.py` (tabela registrada como span Prisma)
  - `tests/integration/security/_sweeps.py`
- **Rotas:** nenhuma própria.
- **Dados:** tabela `LiteLLM_DLPEventLogs`. A migração só cria tabela e índices.
- **Testes:** `test_dlp_event_log.py`.
- **Regra para quem muda:** migração nova é card e PR isolados e nunca reescreve linhas.

## F4 API de eventos DLP

- **O quê:** `GET /dlp/events` (lista paginada, filtrada por team) e `GET /dlp/events/overview` (tendência diária no fuso `tz` informado).
- **Card:** M3 (CM-89, CM-90, CM-93).
- **Próprios:**
  - `litellm/proxy/guardrails/dlp_events_endpoints.py`
  - `tests/unit/proxy/guardrails/test_dlp_events_endpoints.py`
  - `tests/integration/database/test_dlp_overview_sql_real_io.py`
- **Contato com o upstream:**
  - `litellm/proxy/guardrails/guardrail_endpoints.py` (inclui o router, `get_user_team_ids`)
  - `litellm/proxy/_types.py` (rotas nas listas de acesso)
  - `litellm/proxy/_lazy_features.py`
  - `litellm/proxy/_lazy_openapi_snapshot.json` (gerado)
  - `tests/unit/proxy/guardrails/test_guardrail_endpoints.py`
- **Rotas:** `GET /dlp/events`, `GET /dlp/events/overview`.
- **Dados:** só lê `LiteLLM_DLPEventLogs`.
- **Testes:** os três arquivos acima.
- **Regra para quem muda:** só `PROXY_ADMIN` e `PROXY_ADMIN_VIEW_ONLY` leem todos os teams. Os demais leem o team da própria key e os teams de que são membros. Toda rota declara `RouteCategory` quando o upstream exigir.

## F5 Dashboards de DLP

- **O quê:** página DLP no console com a visão geral (eventos, tendência, comparação com o período anterior) e a aba de eventos com o painel do prompt mascarado.
- **Card:** M3 (CM-86, CM-91, CM-92).
- **Próprios:**
  - `litellm/ui/litellm-dashboard/src/app/(dashboard)/dlp/**`
  - `litellm/ui/litellm-dashboard/src/app/(dashboard)/hooks/dlp/**`
- **Contato com o upstream:**
  - `litellm/ui/litellm-dashboard/src/components/LeftNav.tsx`
  - `litellm/ui/litellm-dashboard/src/components/page_metadata.ts`
  - `litellm/ui/litellm-dashboard/src/app/(dashboard)/layout.tsx`
  - `litellm/ui/litellm-dashboard/src/app/(dashboard)/legacyPageRoutes.ts`
  - `litellm/ui/litellm-dashboard/src/lib/http/schema.d.ts` (gerado)
  - `litellm/ui/litellm-dashboard/src/i18n/locales/en.json`
- **Rotas:** consome a F4.
- **Dados:** nenhum direto.
- **Testes:** `DlpEventsView.test.tsx`, `DlpOverviewView.test.tsx`, `dlpOverview.test.ts`, `useDlpEvents.test.ts`.

## F6 Codegraph e regras de agente

- **O quê:** índice de código Python e TypeScript servido por MCP, hooks que exigem o codegraph antes de busca textual e aprovação humana para escrever skills, e as skills `netguard-*`, entre elas o `netguard-foundation` com os princípios de engenharia do NetGuard.
- **Próprios:**
  - `.github/codegraph/**`
  - `.claude/**`
  - `.mcp.json`
- **Contato com o upstream:**
  - `.github/semgrep/rules/security/no-claude-directory.yml`
  - `.github/ci-coverage-allowlist.yml`
- **Rotas:** nenhuma.
- **Dados:** nenhum.
- **Testes:** `.github/codegraph/tests/**`.

## F7 Processo de entrega

- **O quê:** branch com o nome do card do Linear, hook `pre-push` que exige a branch padrão, limite de entradas na raiz, seleção de testes afetados no CI, e o check `feature-map`, que recusa PR que muda código de uma feature sem atualizar este mapa.
- **Próprios:**
  - `.github/workflows/linear-branch-name.yml`
  - `.github/workflows/feature-map.yml`
  - `.github/scripts/ci/check_feature_map.py`
  - `tests/unit/test_check_feature_map.py`
  - `litellm/scripts/githooks/pre-push`
  - `.github/scripts/ci/select_affected_tests.py`
  - `tests/unit/test_select_affected_tests.py`
  - `.github/netguard/**`
- **Contato com o upstream:**
  - `litellm/scripts/install_git_hooks.sh`
  - `.github/workflows/root-entry-limit.yml`
  - `.github/workflows/test-unit.yml`
  - `tests/unit/test_git_hooks.py`
- **Rotas:** nenhuma.
- **Dados:** nenhum.

## Adaptações do fork

Não são features, mas um sync precisa preservá-las.

- **Branch padrão `master`:** os workflows e actions do upstream trocam `main` por `master` em `branches:` e `github.ref`. Ao trazer um workflow novo do upstream, troque também.
  - `.github/workflows/*.yml`
  - `.github/actions/**`
