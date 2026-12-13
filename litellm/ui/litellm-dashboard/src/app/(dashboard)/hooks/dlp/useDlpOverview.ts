import { $api } from "@/lib/http/api";
import type { components } from "@/lib/http/schema";

export type DlpOverview = components["schemas"]["DLPOverviewResponse"];

export interface DlpOverviewQuery {
  accessToken: string | null;
  startDate: string;
  endDate: string;
  timeZone: string;
}

export const useDlpOverview = ({ accessToken, startDate, endDate, timeZone }: DlpOverviewQuery) =>
  $api.useQuery(
    "get",
    "/dlp/events/overview",
    { params: { query: { start_date: startDate, end_date: endDate, tz: timeZone } } },
    { enabled: Boolean(accessToken && startDate && endDate) },
  );
