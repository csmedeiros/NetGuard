import { keepPreviousData } from "@tanstack/react-query";
import { $api } from "@/lib/http/api";
import type { components } from "@/lib/http/schema";

export type DlpEvent = components["schemas"]["DLPEventRow"];
export type DlpAction = "route" | "block";

export const DLP_EVENTS_REFRESH_MS = 15_000;

export interface DlpEventsQuery {
  accessToken: string | null;
  startDate: string;
  endDate: string;
  timeZone: string;
  action: DlpAction | null;
  rule: string | null;
  teamId: string | null;
  page: number;
  pageSize: number;
}

export const useDlpEvents = ({
  accessToken,
  startDate,
  endDate,
  timeZone,
  action,
  rule,
  teamId,
  page,
  pageSize,
}: DlpEventsQuery) =>
  $api.useQuery(
    "get",
    "/dlp/events",
    {
      params: {
        query: {
          start_date: startDate,
          end_date: endDate,
          tz: timeZone,
          action,
          rule,
          team_id: teamId,
          page,
          page_size: pageSize,
        },
      },
    },
    {
      enabled: Boolean(accessToken && startDate && endDate),
      placeholderData: keepPreviousData,
      refetchInterval: DLP_EVENTS_REFRESH_MS,
    },
  );
