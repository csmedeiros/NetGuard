import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import { type DlpAction, type DlpEvent, useDlpEvents } from "@/app/(dashboard)/hooks/dlp/useDlpEvents";
import { DataTablePagination } from "@/components/shared/DataTable/DataTablePagination";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { UiLoadingSpinner } from "@/components/ui/ui-loading-spinner";

const ALL = "all";
const ACTIONS: readonly DlpAction[] = ["route", "block"];
const TIME_FORMAT: Intl.DateTimeFormatOptions = {
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hourCycle: "h23",
};
const DEFAULT_PAGE_SIZE = 25;

interface DlpEventsViewProps {
  accessToken: string | null;
  startDay: string;
  endDay: string;
  timeZone: string;
  teams: readonly (string | null)[];
  rules: readonly (string | null)[];
}

export const formatEventTime = (startTime: string, timeZone: string) =>
  new Intl.DateTimeFormat("en-CA", { ...TIME_FORMAT, timeZone }).format(new Date(startTime)).replace(",", "");

const nullable = (value: string) => (value === ALL ? null : value);

const asAction = (value: string): DlpAction | null => (value === "route" || value === "block" ? value : null);

function FilterSelect({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string;
  options: readonly string[];
  onChange: (value: string) => void;
}) {
  const { t } = useTranslation();
  const items = [{ value: ALL, label: t("dlpDashboard.filters.all") }, ...options.map((o) => ({ value: o, label: o }))];
  return (
    <Select items={items} value={value} onValueChange={(next) => onChange(typeof next === "string" ? next : ALL)}>
      <SelectTrigger aria-label={label} className="w-48">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {items.map((item) => (
          <SelectItem key={item.value} value={item.value}>
            {item.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

const messageText = (message: unknown) => {
  if (typeof message === "object" && message !== null && "content" in message) {
    const content = (message as { content: unknown }).content;
    return typeof content === "string" ? content : JSON.stringify(content, null, 2);
  }
  return JSON.stringify(message, null, 2);
};

const messageRole = (message: unknown) =>
  typeof message === "object" && message !== null && "role" in message ? String(message.role) : "";

function EventDetail({ event, timeZone, onClose }: { event: DlpEvent | null; timeZone: string; onClose: () => void }) {
  const { t } = useTranslation();
  const messages = Array.isArray(event?.masked_messages) ? event.masked_messages : [event?.masked_messages];
  return (
    <Sheet open={event !== null} onOpenChange={(open) => !open && onClose()}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-xl">
        <SheetHeader>
          <SheetTitle>{t("dlpDashboard.detail.title")}</SheetTitle>
          <SheetDescription>
            {event ? `${formatEventTime(event.start_time, timeZone)} · ${event.matched_rules.join(", ")}` : ""}
          </SheetDescription>
        </SheetHeader>
        <div className="flex flex-col gap-3 px-4 pb-4">
          <p className="text-xs text-muted-foreground">{t("dlpDashboard.detail.maskedOnly")}</p>
          {messages.map((message, index) => (
            <div key={index} className="rounded-md border p-3">
              <p className="mb-1 text-xs font-medium uppercase text-muted-foreground">{messageRole(message)}</p>
              <pre className="whitespace-pre-wrap break-words font-mono text-sm">{messageText(message)}</pre>
            </div>
          ))}
        </div>
      </SheetContent>
    </Sheet>
  );
}

function EventsTable({
  events,
  timeZone,
  onOpen,
}: {
  events: readonly DlpEvent[];
  timeZone: string;
  onOpen: (event: DlpEvent) => void;
}) {
  const { t } = useTranslation();
  return (
    <Table aria-label={t("dlpDashboard.tabs.events")} className="table-fixed">
      <TableHeader>
        <TableRow>
          <TableHead className="w-44">{t("dlpDashboard.columns.time")}</TableHead>
          <TableHead>{t("dlpDashboard.team")}</TableHead>
          <TableHead className="w-24">{t("dlpDashboard.columns.action")}</TableHead>
          <TableHead>{t("dlpDashboard.rule")}</TableHead>
          <TableHead>{t("dlpDashboard.columns.model")}</TableHead>
          <TableHead>{t("dlpDashboard.destination")}</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {events.map((event) => (
          <TableRow key={event.id} className="cursor-pointer" onClick={() => onOpen(event)}>
            <TableCell className="font-mono text-xs">{formatEventTime(event.start_time, timeZone)}</TableCell>
            <TableCell className="truncate" title={event.team_id ?? undefined}>
              {event.team_id ?? t("dlpDashboard.noTeam")}
            </TableCell>
            <TableCell>
              <Badge variant={event.action === "block" ? "destructive" : "secondary"}>{event.action}</Badge>
            </TableCell>
            <TableCell className="truncate">{event.matched_rules.join(", ")}</TableCell>
            <TableCell className="truncate">{event.model_group}</TableCell>
            <TableCell className="truncate">{event.routed_model_group ?? "-"}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

export default function DlpEventsView({ accessToken, startDay, endDay, timeZone, teams, rules }: DlpEventsViewProps) {
  const { t } = useTranslation();
  const [action, setAction] = useState(ALL);
  const [rule, setRule] = useState(ALL);
  const [team, setTeam] = useState(ALL);
  const [page, setPage] = useState(0);
  const [pageSize, setPageSize] = useState(DEFAULT_PAGE_SIZE);
  const [selected, setSelected] = useState<DlpEvent | null>(null);
  const query = {
    accessToken,
    startDate: startDay,
    endDate: endDay,
    timeZone,
    action: asAction(action),
    rule: nullable(rule),
    teamId: nullable(team),
    page: page + 1,
    pageSize,
  };
  const { data, isLoading, isError } = useDlpEvents(query);
  const filter = (set: (value: string) => void) => (value: string) => {
    set(value);
    setPage(0);
  };
  const teamOptions = teams.filter((value): value is string => value !== null);
  const ruleOptions = rules.filter((value): value is string => value !== null);

  return (
    <Card>
      <CardContent className="flex flex-col gap-4 pt-6">
        <div className="flex flex-wrap gap-2">
          <FilterSelect
            label={t("dlpDashboard.columns.action")}
            value={action}
            options={ACTIONS}
            onChange={filter(setAction)}
          />
          <FilterSelect label={t("dlpDashboard.rule")} value={rule} options={ruleOptions} onChange={filter(setRule)} />
          <FilterSelect label={t("dlpDashboard.team")} value={team} options={teamOptions} onChange={filter(setTeam)} />
        </div>
        {isLoading && <UiLoadingSpinner />}
        {isError && (
          <p role="alert" className="text-sm text-destructive">
            {t("dlpDashboard.loadError")}
          </p>
        )}
        {data && data.events.length === 0 && (
          <p className="py-10 text-center text-sm text-muted-foreground">{t("dlpDashboard.empty")}</p>
        )}
        {data && data.events.length > 0 && (
          <EventsTable events={data.events} timeZone={timeZone} onOpen={setSelected} />
        )}
        {data && (
          <DataTablePagination
            page={page}
            pageSize={pageSize}
            rowCount={data.total}
            onPageChange={setPage}
            onPageSizeChange={(size) => {
              setPageSize(size);
              setPage(0);
            }}
          />
        )}
        <EventDetail event={selected} timeZone={timeZone} onClose={() => setSelected(null)} />
      </CardContent>
    </Card>
  );
}
