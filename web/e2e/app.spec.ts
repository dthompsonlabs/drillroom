import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";
import { expect, test } from "@playwright/test";

const PAGES = ["/", "/start/lost-laptop", "/past", "/display"];
const LOOKS = [
  { name: "light", display: { theme: "light" } },
  { name: "dark", display: { theme: "dark" } },
  { name: "light, high contrast", display: { theme: "light", contrast: "high" } },
  { name: "dark, high contrast", display: { theme: "dark", contrast: "high" } },
  { name: "light, color-blind safe", display: { theme: "light", colors: "safe" } },
  { name: "dark, color-blind safe", display: { theme: "dark", colors: "safe" } },
  { name: "largest text, legible typeface", display: { text: "150", font: "legible" } },
];

let problems: string[] = [];
test.beforeEach(({ page }) => {
  problems = [];
  page.on("pageerror", (error) => problems.push(error.message));
  page.on("console", (message) => message.type() === "error" && problems.push(message.text()));
});
test.afterEach(() => expect(problems).toEqual([]));

async function open(page: Page, path: string) {
  await page.goto(path);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await page.waitForLoadState("networkidle");
}

for (const look of LOOKS) {
  test(`every page is accessible and fits: ${look.name} @every-size`, async ({ page }) => {
    await page.addInitScript((value) => localStorage.setItem("drillroom-display", value), JSON.stringify(look.display));
    const rows: { id: string; state: string; example: number }[] = await (await page.request.get("/api/exercises")).json();
    const paused = rows.find((row) => row.example === 1 && row.state !== "finished")?.id;
    const done = rows.find((row) => row.example === 1 && row.state === "finished")?.id;
    for (const path of [...PAGES, `/exercises/${paused}`, `/exercises/${done}/review`]) {
      await open(page, path);
      const result = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
      expect(result.violations.map((v) => `${path} ${v.id}: ${v.nodes[0]?.target}`)).toEqual([]);
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), `${path} scrolls sideways`).toBeLessThanOrEqual(0);
    }
  });
}

test("display settings are kept after a reload", async ({ page }) => {
  await open(page, "/display");
  await page.getByRole("radio", { name: "Dark" }).check();
  await page.getByRole("radio", { name: "Largest" }).check();
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await expect(page.locator("html")).toHaveAttribute("data-text", "150");
  await page.getByRole("button", { name: "Reset all" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-text", "100");
});

const begin = async (page: Page, pace = "Full time") => {
  await open(page, "/start/lost-laptop");
  await page.getByLabel("Team name").fill("Browser test");
  await page.getByRole("radio", { name: pace }).check();
  await page.getByRole("button", { name: "Open the exercise room" }).click();
  await expect(page.getByRole("heading", { name: "What has happened" })).toBeVisible();
};
const decide = async (page: Page, who: string, action: string, target: string) => {
  const form = page.locator("form", { has: page.getByRole("button", { name: "Log this decision" }) });
  await form.getByRole("combobox", { name: "Who", exact: true }).selectOption({ label: who });
  await form.getByRole("combobox", { name: "Does what" }).selectOption({ label: action });
  await form.getByRole("combobox", { name: "To what or whom" }).selectOption({ label: target });
  await form.getByRole("button", { name: "Log this decision" }).click();
};

test("a whole exercise, from the first event to the review", async ({ page }) => {
  await begin(page);
  await decide(page, "IT support", "Lock", "the laptop, from a distance");
  await expect(page.locator(".log")).toContainText("Lock: the laptop, from a distance");
  await page.getByRole("button", { name: "Next event" }).click();
  await expect(page.locator(".feed > li")).toHaveCount(1);
  await page.getByRole("button", { name: "Finish", exact: true }).click();
  await page.getByRole("button", { name: "Finish and see the review" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("of 10 goals met");
  await page.getByRole("button", { name: /^Credit this goal/ }).first().click();
  await page.getByLabel("What did the team do?").fill("They did it by phone");
  await page.getByRole("button", { name: "Give credit" }).click();
  await expect(page.locator(".credit")).toHaveText("They did it by phone");
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download" }).click();
  expect((await download).suggestedFilename()).toBe("review.md");
});

test("the clock runs and pauses", async ({ page }) => {
  await begin(page, "Short");
  await page.getByRole("button", { name: "Start the clock" }).click();
  await expect(page.locator(".digits")).not.toHaveText("0:00", { timeout: 5000 });
  await page.getByRole("button", { name: "Pause" }).click();
  await expect(page.getByRole("button", { name: "Resume" })).toBeVisible();
  const stopped = await page.locator(".digits").textContent();
  await page.waitForTimeout(1500);
  await expect(page.locator(".digits")).toHaveText(stopped ?? "");
});

test("an exercise without a clock shows no times", async ({ page }) => {
  await begin(page, "No clock");
  await expect(page.locator("time")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Start the clock" })).toHaveCount(0);
  await page.getByRole("button", { name: "Next event" }).click();
  await expect(page.locator(".digits")).toHaveText("2");
});

test("a decision can be undone and a person answers", async ({ page }) => {
  await begin(page);
  await decide(page, "IT support", "Lock", "the laptop, from a distance");
  await page.getByRole("button", { name: /^Undo/ }).click();
  await expect(page.getByText("Nothing decided yet.")).toBeVisible();
  await page.locator(".asks button").first().click();
  await expect(page.locator(".chat")).toContainText("Prepared line");
});

test("facilitator notes stay closed until someone opens them", async ({ page }) => {
  await begin(page);
  await expect(page.locator(".facilitator")).toHaveCount(0);
  await page.getByText("Facilitator notes").click();
  await expect(page.locator(".facilitator")).toContainText("Next:");
});

test("a scenario file can be added, and a wrong one is explained", async ({ page }) => {
  await open(page, "/");
  const text = await (await page.request.get("/api/scenarios/lost-laptop.json")).text();
  const own = JSON.stringify({ ...JSON.parse(text), id: "browser-test", title: "Our own scenario" });
  const input = page.getByLabel("Add a scenario file");
  await input.setInputFiles({ name: "own.json", mimeType: "application/json", buffer: Buffer.from(own) });
  await expect(page.getByRole("heading", { name: "Our own scenario" })).toBeVisible();
  await input.setInputFiles({ name: "bad.json", mimeType: "application/json", buffer: Buffer.from("{}") });
  await expect(page.getByRole("alert")).toContainText("This scenario can't be used");
  problems = problems.filter((line) => !line.includes("409"));
  await page.getByRole("button", { name: "Delete Our own scenario" }).click();
  await page.getByRole("button", { name: "Delete scenario" }).click();
  await expect(page.getByRole("heading", { name: "Our own scenario" })).toHaveCount(0);
});

test("an exercise can be deleted", async ({ page }) => {
  await open(page, "/start/changed-bank-details");
  await page.getByLabel("Team name").fill("Delete me");
  await page.getByRole("button", { name: "Open the exercise room" }).click();
  await expect(page.getByRole("heading", { name: "What has happened" })).toBeVisible();
  await open(page, "/past");
  await page.getByRole("button", { name: /Delete me/ }).click();
  await page.getByRole("button", { name: "Delete exercise" }).click();
  await expect(page.getByText("Delete me")).toHaveCount(0);
});
