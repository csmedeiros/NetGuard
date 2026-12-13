import { ShieldCheck } from "lucide-react";
import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import { useDlpOverview, type DlpOverview } from "@/app/(dashboard)/hooks/dlp/useDlpOverview";
import { MetricCard } from "@/components/GuardrailsMonitor/MetricCard";
import AdvancedDatePicker from "@/components/shared/advanced_date_picker";
import { BarChart } from "@/components/shared/charts";
import type { DateRangePickerValue } from "@/components/shared/date_picker_types";
import { PageHeader, PageHeaderControls, PageHeaderDescription, PageHeaderTitle } from "@/components/shared/PageHeader";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  NUMERIC_CELL_CLASS,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { UiLoadingSpinner } from "@/components/ui/ui-loading-spinner";
import DlpEventsView from "./DlpEventsView";
import {
  DLP_DEFAULT_RANGE_DAYS,
  DLP_MAX_RANGE_DAYS,
  changeVersusPrevious,
  fillTrend,
  localDay,
  rangeDays,
  trendActions,
} from "./dlpOverview";

interface DlpOverviewViewProps {
  accessToken: string | null;
  timeZone?: string;
  now?: Date;
}

const initialRange = (now: Date): DateRangePickerValue => {
  const from = new Date(now);
  from.setDate(from.getDate() - (DLP_DEFAULT_RANGE_DAYS - 1));
  return { from, to: new Date(now) };
};

function CountTable({
  title,
  keyLabel,
  rows,
  emptyKey,
}: {
  title: string;
  keyLabel: string;
  rows: DlpOverview["by_team"];
  emptyKey: string;
}) {
  const { t } = useTranslation();
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base font-semibold">{title}</CardTitle>
      </CardHeader>
      <CardContent>
        <Table aria-label={title} className="table-fixed">
          <TableHeader>
            <TableRow>
              <TableHead>{keyLabel}</TableHead>
              <TableHead className={`w-24 ${NUMERIC_CELL_CLASS}`}>{t("dlpDashboard.events")}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((row) => (
              <TableRow key={row.key ?? ""}>
                <TableCell className="truncate" title={row.key ?? emptyKey}>
                  {row.key ?? emptyKey}
                </TableCell>
                <TableCell className={NUMERIC_CELL_CLASS}>{row.count.toLocaleString()}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}

function OverviewBody({ overview, startDay, endDay }: { overview: DlpOverview; startDay: string; endDay: string }) {
  const { t } = useTranslation();
  if (overview.total === 0) {
    return <p className="py-16 text-center text-sm text-muted-foreground">{t("dlpDashboard.empty")}</p>;
  }
  const change = changeVersusPrevious(overview.total, overview.previous_total);
  const actions = trendActions(overview.trend);
  return (
    <div className="flex flex-col gap-4">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <MetricCard
          label={t("dlpDashboard.total")}
          value={overview.total.toLocaleString()}
          icon={<ShieldCheck className="h-4 w-4" />}
          subtitle={
            change === null
              ? t("dlpDashboard.noPrevious")
              : t("dlpDashboard.versusPrevious", { change: `${change >= 0 ? "+" : ""}${(change * 100).toFixed(1)}%` })
          }
        />
        <MetricCard label={t("dlpDashboard.routed")} value={(overview.totals.route ?? 0).toLocaleString()} />
        <MetricCard label={t("dlpDashboard.blocked")} value={(overview.totals.block ?? 0).toLocaleString()} />
        <MetricCard
          label={t("dlpDashboard.protectedShare")}
          value={`${(overview.protected_share * 100).toFixed(1)}%`}
        />
      </div>
      <Card>
        <CardHeader>
          <CardTitle className="text-base font-semibold">{t("dlpDashboard.trend")}</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="h-72">
            <BarChart
              data={fillTrend(overview.trend, startDay, endDay)}
              index="date"
              categories={actions}
              valueFormatter={(v) => v.toLocaleString()}
              yAxisWidth={48}
              showLegend
              stack
              className="h-full"
            />
          </div>
        </CardContent>
      </Card>
      <div className="grid gap-4 lg:grid-cols-3">
        <CountTable
          title={t("dlpDashboard.byTeam")}
          keyLabel={t("dlpDashboard.team")}
          rows={overview.by_team}
          emptyKey={t("dlpDashboard.noTeam")}
        />
        <CountTable
          title={t("dlpDashboard.byRule")}
          keyLabel={t("dlpDashboard.rule")}
          rows={overview.by_rule}
          emptyKey="-"
        />
        <CountTable
          title={t("dlpDashboard.byDestination")}
          keyLabel={t("dlpDashboard.destination")}
          rows={overview.by_destination}
          emptyKey="-"
        />
      </div>
    </div>
  );
}

function OverviewState({
  tooLong,
  isLoading,
  isError,
  data,
  startDay,
  endDay,
}: {
  tooLong: boolean;
  isLoading: boolean;
  isError: boolean;
  data: DlpOverview | undefined;
  startDay: string;
  endDay: string;
}) {
  const { t } = useTranslation();
  if (tooLong) {
    return (
      <p role="alert" className="text-sm text-destructive">
        {t("dlpDashboard.rangeTooLong", { days: DLP_MAX_RANGE_DAYS })}
      </p>
    );
  }
  if (isLoading) return <UiLoadingSpinner />;
  if (isError || !data) {
    return (
      <p role="alert" className="text-sm text-destructive">
        {t("dlpDashboard.loadError")}
      </p>
    );
  }
  return <OverviewBody overview={data} startDay={startDay} endDay={endDay} />;
}

export default function DlpOverviewView({
  accessToken,
  timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone,
  now = new Date(),
}: DlpOverviewViewProps) {
  const { t } = useTranslation();
  const [range, setRange] = useState<DateRangePickerValue>(() => initialRange(now));
  const startDay = range.from ? localDay(range.from) : "";
  const endDay = range.to ? localDay(range.to) : "";
  const tooLong = Boolean(startDay && endDay) && rangeDays(startDay, endDay) > DLP_MAX_RANGE_DAYS;
  const query = { accessToken: tooLong ? null : accessToken, startDate: startDay, endDate: endDay, timeZone };
  const { data, isLoading, isError } = useDlpOverview(query);

  return (
    <div className="flex flex-col gap-6">
      <PageHeader>
        <PageHeaderTitle>
          <ShieldCheck />
          {t("dlpDashboard.title")}
        </PageHeaderTitle>
        <PageHeaderDescription>{t("dlpDashboard.description", { timeZone })}</PageHeaderDescription>
        <PageHeaderControls className="justify-end">
          <AdvancedDatePicker value={range} onValueChange={setRange} label="" showTimeRange={false} />
        </PageHeaderControls>
      </PageHeader>
      <Tabs defaultValue="overview">
        <TabsList variant="line">
          <TabsTrigger value="overview">{t("dlpDashboard.tabs.overview")}</TabsTrigger>
          <TabsTrigger value="events">{t("dlpDashboard.tabs.events")}</TabsTrigger>
        </TabsList>
        <TabsContent value="overview" className="pt-4">
          <OverviewState
            tooLong={tooLong}
            isLoading={isLoading}
            isError={isError}
            data={data}
            startDay={startDay}
            endDay={endDay}
          />
        </TabsContent>
        <TabsContent value="events" className="pt-4">
          {tooLong ? (
            <p role="alert" className="text-sm text-destructive">
              {t("dlpDashboard.rangeTooLong", { days: DLP_MAX_RANGE_DAYS })}
            </p>
          ) : (
            <DlpEventsView
              key={`${startDay}|${endDay}|${timeZone}`}
              accessToken={accessToken}
              startDay={startDay}
              endDay={endDay}
              timeZone={timeZone}
              teams={data?.by_team.map((row) => row.key) ?? []}
              rules={data?.by_rule.map((row) => row.key) ?? []}
            />
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}
