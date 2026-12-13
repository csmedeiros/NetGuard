import test, { expect } from "@playwright/test";
import type { Page as PlaywrightPage } from "@playwright/test";
import { ADMIN_STORAGE_PATH } from "../../constants";
import { dismissFeedbackPopup } from "../../helpers/navigation";

const BRAND_TOKENS = {
  light: {
    "--primary": "#a85400",
    "--background": "#ffffff",
    "--ring": "#a85400",
  },
  dark: {
    "--primary": "#ff8200",
    "--background": "#202020",
    "--ring": "#ffa95c",
  },
} as const;

const OPTIONAL_RUNTIME_CONFIG = "/ui/litellm-runtime-config.json";

const ROUTES = [
  "/ui",
  "/ui/models-and-endpoints/",
  "/ui?page=teams",
  "/ui?page=users",
] as const;

async function openWithTheme(
  page: PlaywrightPage,
  theme: "light" | "dark",
  route: string,
): Promise<void> {
  await page.addInitScript(
    (value) => window.localStorage.setItem("theme", value),
    theme,
  );
  await page.goto(route);
  await expect(page.getByRole("complementary")).toBeVisible();
  await dismissFeedbackPopup(page);
  await page.waitForLoadState("networkidle");
}

async function rootToken(page: PlaywrightPage, name: string): Promise<string> {
  return page.evaluate((token) => {
    const probe = document.createElement("div");
    probe.style.color = `var(${token})`;
    document.body.appendChild(probe);
    const resolved = getComputedStyle(probe).color;
    probe.remove();
    return resolved;
  }, name);
}

function rgb(hex: string): string {
  const [r, g, b] = [1, 3, 5].map((start) =>
    parseInt(hex.slice(start, start + 2), 16),
  );
  return `rgb(${r}, ${g}, ${b})`;
}

test.describe("Netcenter Cyber visual identity", () => {
  test.use({ storageState: ADMIN_STORAGE_PATH });

  test("opens in the dark Netcenter theme when no theme was chosen", async ({
    page,
  }) => {
    await page.goto("/ui");
    await expect(page.getByRole("complementary")).toBeVisible();
    await expect(page.locator("html")).toHaveClass(/\bdark\b/);
    expect(await rootToken(page, "--primary")).toBe(
      rgb(BRAND_TOKENS.dark["--primary"]),
    );
  });

  for (const theme of ["light", "dark"] as const) {
    test(`applies the ${theme} brand tokens`, async ({ page }) => {
      await openWithTheme(page, theme, "/ui");
      await expect(page.locator("html")).toHaveClass(
        new RegExp(`\\b${theme}\\b`),
      );
      for (const [token, value] of Object.entries(BRAND_TOKENS[theme])) {
        expect(await rootToken(page, token), token).toBe(rgb(value));
      }
    });
  }

  test("frames the dark theme with the netguard wordmark and a dark top bar", async ({
    page,
  }) => {
    await openWithTheme(page, "dark", "/ui");
    const logo = page
      .locator("header img:visible, [data-sidebar=header] img:visible")
      .first();
    await expect(logo).toBeVisible();
    const orangePixels = await logo.evaluate(async (img: HTMLImageElement) => {
      await img.decode();
      const canvas = document.createElement("canvas");
      canvas.width = img.naturalWidth;
      canvas.height = img.naturalHeight;
      const context = canvas.getContext("2d")!;
      context.drawImage(img, 0, 0);
      const { data } = context.getImageData(0, 0, canvas.width, canvas.height);
      let count = 0;
      for (let i = 0; i < data.length; i += 4) {
        if (
          data[i + 3] > 200 &&
          data[i] > 230 &&
          data[i + 1] > 110 &&
          data[i + 1] < 150 &&
          data[i + 2] < 40
        )
          count++;
      }
      return count;
    });
    expect(orangePixels).toBeGreaterThan(500);
    const topBar = await page
      .locator("header.h-14")
      .first()
      .evaluate((el) => getComputedStyle(el).backgroundColor);
    expect(topBar).toBe(rgb("#171717"));
  });

  test("renders body text in Barlow and headings in Sora from self-hosted files", async ({
    page,
  }) => {
    const fontRequests: string[] = [];
    page.on("request", (request) => {
      if (request.resourceType() === "font") fontRequests.push(request.url());
    });
    await openWithTheme(page, "light", "/ui/models-and-endpoints/");
    await page.evaluate(() => document.fonts.ready);

    const loaded = await page.evaluate(() => {
      const families: string[] = [];
      document.fonts.forEach((font) => {
        if (font.status === "loaded") families.push(font.family);
      });
      return families;
    });
    expect(loaded.join(" ")).toMatch(/barlow/i);
    expect(loaded.join(" ")).toMatch(/sora/i);
    expect(
      await page.evaluate(() => getComputedStyle(document.body).fontFamily),
    ).toMatch(/barlow/i);
    const heading = page
      .getByRole("main")
      .getByRole("heading", { name: "Model Management", exact: true })
      .first();
    expect(
      await heading.evaluate((element) => getComputedStyle(element).fontFamily),
    ).toMatch(/sora/i);

    const origin = new URL(page.url()).origin;
    expect(fontRequests.length).toBeGreaterThan(0);
    expect(
      fontRequests.filter((url) => new URL(url).origin !== origin),
    ).toEqual([]);
  });

  test("loads the main routes without console errors in both themes", async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on("console", (message) => {
      if (message.type() !== "error") return;
      if (message.location().url.endsWith(OPTIONAL_RUNTIME_CONFIG)) return;
      errors.push(message.text());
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
