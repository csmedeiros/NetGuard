import { render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { DlpOverview } from "@/app/(dashboard)/hooks/dlp/useDlpOverview";
import DlpOverviewView from "./DlpOverviewView";

const useDlpOverviewMock = vi.fn();
vi.mock("@/app/(dashboard)/hooks/dlp/useDlpOverview", () => ({
  useDlpOverview: (...args: unknown[]) => useDlpOverviewMock(...args),
}));

vi.mock("@/components/shared/charts", () => ({
  BarChart: ({ data, categories }: { data: unknown[]; categories: string[] }) => (
    <div>{`chart ${data.length} days ${categories.join(",")}`}</div>
  ),
}));

const overview: DlpOverview = {
  totals: { route: 6, block: 2, allow: 2 },
  total: 10,
  protected_share: 0.8,
  previous_total: 8,
  trend: [{ day: "2026-12-12", action: "route", count: 6 }],
  by_team: [
    { key: "team-a", count: 7 },
    { key: null, count: 3 },
  ],
  by_rule: [{ key: "br_cpf", count: 5 }],
  by_destination: [{ key: "local-model", count: 6 }],
};

const NOW = new Date(2026, 11, 13, 10);

describe("DlpOverviewView", () => {
  beforeEach(() => {
    useDlpOverviewMock.mockReset();
  });

  it("asks for the last 7 local days in the browser time zone", () => {
    useDlpOverviewMock.mockReturnValue({ data: overview, isLoading: false, isError: false });

    render(<DlpOverviewView accessToken="token" timeZone="America/Sao_Paulo" now={NOW} />);

    const lastSevenLocalDays = {
      accessToken: "token",
      startDate: "2026-12-07",
      endDate: "2026-12-13",
      timeZone: "America/Sao_Paulo",
    };
    expect(useDlpOverviewMock).toHaveBeenCalledWith(lastSevenLocalDays);
  });

  it("renders the numbers from the API response", () => {
    useDlpOverviewMock.mockReturnValue({ data: overview, isLoading: false, isError: false });

    render(<DlpOverviewView accessToken="token" timeZone="UTC" now={NOW} />);

    expect(screen.getByRole("group", { name: "Events" })).toHaveTextContent("10");
    expect(screen.getByRole("group", { name: "Routed" })).toHaveTextContent("6");
    expect(screen.getByRole("group", { name: "Blocked" })).toHaveTextContent("2");
    expect(screen.getByRole("group", { name: "Protected share" })).toHaveTextContent("80.0%");
    expect(screen.getByRole("group", { name: "Events" })).toHaveTextContent("+25.0% vs previous period");
    expect(screen.getByRole("group", { name: "Protected share" })).not.toHaveTextContent("vs previous period");
    expect(screen.getByText("chart 7 days route")).toBeInTheDocument();
    const teams = screen.getByRole("table", { name: "By team" });
    expect(within(teams).getByRole("row", { name: "team-a 7" })).toBeInTheDocument();
    expect(within(teams).getByRole("row", { name: "No team 3" })).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "By rule" })).toHaveTextContent("br_cpf5");
    expect(screen.getByRole("table", { name: "By destination" })).toHaveTextContent("local-model6");
  });

  it("shows the empty state when the period has no events", () => {
    useDlpOverviewMock.mockReturnValue({
      data: {
        ...overview,
        totals: {},
        total: 0,
        protected_share: 0,
        trend: [],
        by_team: [],
        by_rule: [],
        by_destination: [],
      },
      isLoading: false,
      isError: false,
    });

    render(<DlpOverviewView accessToken="token" timeZone="UTC" now={NOW} />);

    expect(screen.getByText("No DLP events in this period.")).toBeInTheDocument();
    expect(screen.queryByRole("group", { name: "Events" })).not.toBeInTheDocument();
  });

  it("shows an error when the API call fails", () => {
    useDlpOverviewMock.mockReturnValue({ data: undefined, isLoading: false, isError: true });

    render(<DlpOverviewView accessToken="token" timeZone="UTC" now={NOW} />);

    expect(screen.getByRole("alert")).toHaveTextContent("Could not load DLP events.");
  });
});
