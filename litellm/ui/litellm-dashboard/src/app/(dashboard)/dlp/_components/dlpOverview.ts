import type { DlpOverview } from "@/app/(dashboard)/hooks/dlp/useDlpOverview";

export const DLP_MAX_RANGE_DAYS = 31;
export const DLP_DEFAULT_RANGE_DAYS = 7;

const pad = (value: number) => String(value).padStart(2, "0");

export const localDay = (moment: Date) =>
  `${moment.getFullYear()}-${pad(moment.getMonth() + 1)}-${pad(moment.getDate())}`;

const dayNumber = (day: string) =>
  Date.UTC(Number(day.slice(0, 4)), Number(day.slice(5, 7)) - 1, Number(day.slice(8, 10))) / 86_400_000;

export const rangeDays = (startDay: string, endDay: string) => dayNumber(endDay) - dayNumber(startDay) + 1;

const daysBetween = (startDay: string, endDay: string) =>
  Array.from({ length: Math.max(rangeDays(startDay, endDay), 0) }, (_, offset) =>
    new Date((dayNumber(startDay) + offset) * 86_400_000).toISOString().slice(0, 10),
  );

export type TrendRow = { date: string } & Record<string, number | string>;

export const trendActions = (trend: DlpOverview["trend"]) => [...new Set(trend.map((point) => point.action))].sort();

export const fillTrend = (trend: DlpOverview["trend"], startDay: string, endDay: string): TrendRow[] => {
  const actions = trendActions(trend);
  const counts = new Map(trend.map((point) => [`${point.day}|${point.action}`, point.count]));
  return daysBetween(startDay, endDay).map((date) => ({
    date,
    ...Object.fromEntries(actions.map((action) => [action, counts.get(`${date}|${action}`) ?? 0])),
  }));
};

export const changeVersusPrevious = (total: number, previousTotal: number): number | null =>
  previousTotal === 0 ? null : (total - previousTotal) / previousTotal;
