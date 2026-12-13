import { describe, expect, it, vi } from "vitest";
import { useDlpEvents } from "./useDlpEvents";

const useQueryMock = vi.fn();
vi.mock("@/lib/http/api", () => ({
  $api: { useQuery: (...args: unknown[]) => useQueryMock(...args) },
}));

describe("useDlpEvents", () => {
  it("maps the query to the /dlp/events parameters", () => {
    const query = {
      accessToken: "token",
      startDate: "2026-12-07",
      endDate: "2026-12-13",
      timeZone: "America/Sao_Paulo",
      action: "block" as const,
      rule: "br_cpf",
      teamId: "team-a",
      page: 3,
      pageSize: 25,
    };
    useDlpEvents(query);
    const [method, path, init, options] = useQueryMock.mock.calls[0];
    expect([method, path]).toEqual(["get", "/dlp/events"]);
    const expected = {
      start_date: "2026-12-07",
      end_date: "2026-12-13",
      tz: "America/Sao_Paulo",
      action: "block",
      rule: "br_cpf",
      team_id: "team-a",
      page: 3,
      page_size: 25,
    };
    expect(init.params.query).toEqual(expected);
    expect(options.enabled).toBe(true);
  });

  it("stays disabled without a token", () => {
    useQueryMock.mockClear();
    const query = {
      accessToken: null,
      startDate: "2026-12-07",
      endDate: "2026-12-13",
      timeZone: "UTC",
      action: null,
      rule: null,
      teamId: null,
      page: 1,
      pageSize: 25,
    };
    useDlpEvents(query);
    expect(useQueryMock.mock.calls[0][3].enabled).toBe(false);
  });
});
