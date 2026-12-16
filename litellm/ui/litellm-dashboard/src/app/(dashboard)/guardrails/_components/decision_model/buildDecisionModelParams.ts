import type { TFunction } from "i18next";
import i18n from "@/i18n/i18n";

export type DecisionCheckAction = "block" | "log" | "route";

export interface DecisionModelCheckDraft {
  id: string;
  name: string;
  instructions: string;
  action: DecisionCheckAction;
  threshold: number;
}

export interface DecisionModelLitellmParams {
  decision_model: string;
  checks: Array<{
    name: string;
    instructions: string;
    action: DecisionCheckAction;
    threshold: number;
  }>;
  sensitive_data_route_to_model?: string;
}

export const hasRouteCheck = (checks: readonly DecisionModelCheckDraft[]): boolean =>
  checks.some((check) => check.action === "route");

export function trimDecisionChecks(checks: readonly DecisionModelCheckDraft[]): readonly DecisionModelCheckDraft[] {
  return checks.map((check) => ({ ...check, name: check.name.trim(), instructions: check.instructions.trim() }));
}

export function duplicateDecisionCheckNames(checks: readonly DecisionModelCheckDraft[]): ReadonlySet<string> {
  const names = trimDecisionChecks(checks)
    .map((check) => check.name)
    .filter(Boolean);
  return new Set(names.filter((name, index) => names.indexOf(name) !== index));
}

export function decisionChecksProblem(
  checks: readonly DecisionModelCheckDraft[],
  t: TFunction = i18n.t.bind(i18n),
  routeModel = "",
): string | null {
  const trimmed = trimDecisionChecks(checks);
  if (trimmed.length === 0) return t("guardrails.decisionModel.problems.noQuestions");
  if (trimmed.some((check) => !check.name || !check.instructions)) {
    return t("guardrails.decisionModel.problems.incompleteQuestion");
  }
  if (duplicateDecisionCheckNames(checks).size > 0) return t("guardrails.decisionModel.problems.duplicateNames");
  if (hasRouteCheck(checks) && !routeModel.trim()) return t("guardrails.decisionModel.problems.noRouteModel");
  return null;
}

const clampThreshold = (value: number): number => Math.min(1, Math.max(0, value));

export function buildDecisionModelParams(
  decisionModel: string,
  checks: readonly DecisionModelCheckDraft[],
  routeModel = "",
): DecisionModelLitellmParams {
  const routeTarget = hasRouteCheck(checks) ? routeModel.trim() : "";
  return {
    ...(routeTarget ? { sensitive_data_route_to_model: routeTarget } : {}),
    decision_model: decisionModel,
    checks: trimDecisionChecks(checks).map((check) => ({
      name: check.name,
      instructions: check.instructions,
      action: check.action,
      threshold: clampThreshold(check.threshold),
    })),
  };
}
