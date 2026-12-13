import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { DlpEvent } from "@/app/(dashboard)/hooks/dlp/useDlpEvents";
import DlpEventsView from "./DlpEventsView";

const useDlpEventsMock = vi.fn();
vi.mock("@/app/(dashboard)/hooks/dlp/useDlpEvents", () => ({
  useDlpEvents: (...args: unknown[]) => useDlpEventsMock(...args),
}));

const event: DlpEvent = {
  id: "evt-1",
  start_time: "2026-12-13T02:30:05+00:00",
  team_id: "team-a",
  api_key: "hashed",
  action: "route",
  matched_rules: ["br_cpf"],
  model_group: "main-model",
  routed_model_group: "sensitive-model",
  masked_messages: [{ role: "user", content: "CPF [BR_CPF_REDACTED] asked for a refund" }],
};

const renderView = () =>
  render(
    <DlpEventsView
      accessToken="token"
      startDay="2026-12-07"
      endDay="2026-12-13"
      timeZone="America/Sao_Paulo"
      teams={["team-a", null]}
      rules={["br_cpf", "email"]}
    />,
  );

const lastQuery = () => useDlpEventsMock.mock.calls.at(-1)?.[0];

describe("DlpEventsView", () => {
  beforeEach(() => {
    useDlpEventsMock.mockReset();
    useDlpEventsMock.mockReturnValue({
      data: { events: [event], total: 60, page: 1, page_size: 25 },
      isLoading: false,
      isError: false,
    });
  });

  it("shows the event time in the given time zone", () => {
    renderView();
    const row = screen.getAllByRole("row")[1];
    expect(row).toHaveTextContent("2026-12-12 23:30:05");
    expect(row).toHaveTextContent("sensitive-model");
  });

  it("sends the range, zone, and first page with no filters", () => {
    renderView();
    const expected = {
      startDate: "2026-12-07",
      endDate: "2026-12-13",
      timeZone: "America/Sao_Paulo",
      action: null,
      rule: null,
      teamId: null,
      page: 1,
      pageSize: 25,
    };
    expect(lastQuery()).toMatchObject(expected);
  });

  it.each([
    ["Action", "block", { action: "block" }],
    ["Rule", "email", { rule: "email" }],
    ["Team", "team-a", { teamId: "team-a" }],
  ])("filtering by %s sends the filter and goes back to the first page", async (label, option, filter) => {
    const user = userEvent.setup();
    renderView();
    await user.click(screen.getByRole("button", { name: /next/i }));
    expect(lastQuery()).toMatchObject({ page: 2 });

    await user.click(screen.getByRole("combobox", { name: label }));
    await user.click(await screen.findByRole("option", { name: option }));

    const expected = { ...filter, page: 1 };
    expect(lastQuery()).toMatchObject(expected);
  });

  it("shows no message card when the event has no stored messages", async () => {
    useDlpEventsMock.mockReturnValue({
      data: { events: [{ ...event, masked_messages: null }], total: 1, page: 1, page_size: 25 },
      isLoading: false,
      isError: false,
    });
    const user = userEvent.setup();
    renderView();
    await user.click(screen.getAllByRole("row")[1]);
    const panel = await screen.findByRole("dialog");
    expect(within(panel).queryByText("null")).not.toBeInTheDocument();
  });

  it("opens the masked prompt of a clicked row", async () => {
    const user = userEvent.setup();
    renderView();
    await user.click(screen.getAllByRole("row")[1]);
    const panel = await screen.findByRole("dialog");
    expect(within(panel).getByText("CPF [BR_CPF_REDACTED] asked for a refund")).toBeInTheDocument();
  });
});
