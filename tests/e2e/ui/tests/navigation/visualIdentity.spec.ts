import test, { expect } from "@playwright/test";
import type { Page as PlaywrightPage } from "@playwright/test";
import { ADMIN_STORAGE_PATH } from "../../constants";
import { dismissFeedbackPopup } from "../../helpers/navigation";

const BRAND_TOKENS = {
  light: { "--primary": "#a85400", "--background": "#ffffff", "--ring": "#a85400" },
  dark: { "--primary": "#ff8200", "--background": "#202020", "--ring": "#ffa95c" },
} as const;

const ROUTES = ["/ui", "/ui/models-and-endpoints/", "/ui?page=teams", "/ui?page=users"] as const;

async function openWithTheme(page: PlaywrightPage, theme: "light" | "dark", route: string): Promise<void> {
  await page.addInitScript((value) => window.localStorage.setItem("theme", value), theme);
  await page.goto(route);
  await expect(page.getByRole("complementary")).toBeVisible();
  await dismissFeedbackPopup(page);
}

async function rootToken(page: PlaywrightPage, name: string): Promise<string> {
  return page.evaluate((token) => getComputedStyle(document.documentElement).getPropertyValue(token).trim(), name);
}

test.describe("Netcenter Cyber visual identity", () => {
  test.use({ storageState: ADMIN_STORAGE_PATH });

  for (const theme of ["light", "dark"] as const) {
    test(`applies the ${theme} brand tokens`, async ({ page }) => {
      await openWithTheme(page, theme, "/ui");
      await expect(page.locator("html")).toHaveClass(new RegExp(`\\b${theme}\\b`));
      for (const [token, value] of Object.entries(BRAND_TOKENS[theme])) {
        expect(await rootToken(page, token), token).toBe(value);
      }
    });
  }

  test("renders body text in Barlow and headings in Sora from self-hosted files", async ({ page }) => {
    const fontRequests: string[] = [];
    page.on("request", (request) => {
      if (request.resourceType() === "font") fontRequests.push(request.url());
    });
    await openWithTheme(page, "light", "/ui/models-and-endpoints/");
    await page.evaluate(() => document.fonts.ready);

    const loaded = await page.evaluate(() =>
      [...document.fonts].filter((font) => font.status === "loaded").map((font) => font.family),
    );
    expect(loaded.join(" ")).toMatch(/barlow/i);
    expect(loaded.join(" ")).toMatch(/sora/i);
    expect(await page.evaluate(() => getComputedStyle(document.body).fontFamily)).toMatch(/barlow/i);
    const heading = page.getByRole("main").getByRole("heading", { name: "Model Management", exact: true });
    expect(await heading.evaluate((element) => getComputedStyle(element).fontFamily)).toMatch(/sora/i);

    const origin = new URL(page.url()).origin;
    expect(fontRequests.length).toBeGreaterThan(0);
    expect(fontRequests.filter((url) => new URL(url).origin !== origin)).toEqual([]);
  });

  test("loads the main routes without console errors in both themes", async ({ page }) => {
    const errors: string[] = [];
    page.on("console", (message) => {
      if (message.type() === "error") errors.push(message.text());
    });
    page.on("pageerror", (error) => errors.push(error.message));
    for (const theme of ["light", "dark"] as const) {
      for (const route of ROUTES) {
        await openWithTheme(page, theme, route);
      }
    }
    expect(errors).toEqual([]);
  });
});
