// Real Studio rehearsal. Run against a fresh, already-running loopback --demo.
// Usage: node studio-ui/tests/pricing-rehearsal.browser.mjs http://127.0.0.1:PORT [--archive PATH]
// Send the role-to-code JSON object on stdin through the in-memory controller.
import assert from "node:assert/strict";
import {
  constants,
  copyFileSync,
  lstatSync,
  readFileSync,
  realpathSync,
} from "node:fs";
import { dirname, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const workflow = "finance-acr-demo-v1";
const roles = [
  "analyst",
  "release-owner",
  "requester",
  "reviewer",
  "developer",
];
const blocks = {
  condition: ["Condition", "Is an OPA in flight?"],
  inFlight: ["In-flight check", "Check in-flight OPA"],
  rules: ["Finance rules", "Evaluate cited changes"],
  model: ["AI summary (draft)", "Draft a request summary"],
  review: ["Review", "Review the exact proposal"],
  save: ["Save result", "Publish the approved proposal"],
};
const exampleCases = [
  {
    name: "rehearsal-above-reference",
    price: "120.01",
    opa: "No",
    action: "Approve",
    route: "Send to review",
    outcome: "Approved",
  },
  {
    name: "rehearsal-below-reference",
    price: "105.01",
    opa: "No",
    action: "Return",
    route: "Return",
    outcome: "Returned",
  },
  {
    name: "rehearsal-opa-in-flight",
    price: "120.01",
    opa: "Yes",
    action: "Return",
    route: "Return",
    outcome: "Returned",
  },
];
const returnReason = "The in-flight agreement needs correction before review.";

let stage = "validate rehearsal inputs";
const passed = [];
const diagnostics = [];
let browser;
let archiveRetained = false;

function archiveDestination(value) {
  const scratch = fileURLToPath(new URL("../../.demo-tmp", import.meta.url));
  const target = resolve(value);
  assert.ok(target.startsWith(scratch + sep));
  const parent = dirname(target);
  assert.equal(realpathSync(parent), parent);
  assert.ok(lstatSync(parent).isDirectory());
  assert.equal(lstatSync(target, { throwIfNoEntry: false }), undefined);
  return target;
}

async function milestone(name, run) {
  stage = name;
  const result = await run();
  passed.push(name);
  return result;
}

const button = (scope, name) =>
  scope.getByRole("button", { name, exact: true });
const heading = (scope, name) =>
  scope.getByRole("heading", { name, exact: true });
const region = (page, name) => page.getByRole("region", { name, exact: true });
const text = (scope, value) => scope.getByText(value, { exact: true });
const view = (page, name) =>
  button(page.getByRole("navigation", { name: "Workspace views" }), name);
const resultRows = (scope) => region(scope, "Case results").locator("tbody tr");
const step = (history, name) =>
  history
    .locator("[data-pricing-step]")
    .filter({ has: heading(history.page(), blocks[name][1]) });

try {
  const supplied = process.argv[2] ?? "";
  assert.match(supplied, /^http:\/\/127\.0\.0\.1:[0-9]{1,5}\/?$/);
  const origin = new URL(supplied).origin;
  assert.ok(Number(new URL(origin).port) >= 1024);
  let archivePath;
  if (process.argv.length !== 3) {
    stage = "validate archive destination";
    assert.equal(process.argv.length, 5);
    assert.equal(process.argv[3], "--archive");
    archivePath = archiveDestination(process.argv[4]);
    stage = "validate rehearsal inputs";
  }
  assert.ok(!process.stdin.isTTY);
  const codes = JSON.parse(readFileSync(0, "utf8"));
  assert.ok(
    roles.every(
      (role) =>
        typeof codes[role] === "string" && /^[\w-]{16,130}$/.test(codes[role]),
    ),
  );
  assert.equal(new Set(roles.map((role) => codes[role])).size, roles.length);

  stage = "launch isolated browser";
  delete process.env.DEBUG;
  delete process.env.PWDEBUG;
  const { chromium } = await import("playwright");
  browser = await chromium.launch({
    headless: true,
    executablePath: process.env.STUDIO_BROWSER_EXECUTABLE,
    args: [
      "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
      "--proxy-server=http://127.0.0.1:1",
      "--proxy-bypass-list=127.0.0.1",
      "--disable-quic",
    ],
  });

  async function signIn(role) {
    const context = await browser.newContext({
      viewport: { width: 1440, height: 1100 },
      serviceWorkers: "block",
    });
    context.setDefaultTimeout(12_000);
    context.setDefaultNavigationTimeout(15_000);
    const page = await context.newPage();
    // Collect classifications only. Browser exception text, URLs, payloads and
    // Playwright action logs can include credentials or source details.
    page.on("pageerror", () => diagnostics.push({ role, kind: "page-error" }));
    page.on("console", (message) => {
      if (message.type() === "error" || message.type() === "warning") {
        diagnostics.push({ role, kind: `console-${message.type()}` });
      }
    });
    page.on("request", (request) => {
      if (new URL(request.url()).origin !== origin) {
        diagnostics.push({
          role,
          kind: "off-origin-request",
          method: request.method(),
        });
      }
    });
    page.on("requestfailed", (request) => {
      if (request.failure()?.errorText !== "net::ERR_ABORTED") {
        diagnostics.push({
          role,
          kind: "request-failed",
          method: request.method(),
        });
      }
    });
    page.on("response", (response) => {
      if (response.status() >= 400) {
        const path = new URL(response.url()).pathname;
        const endpoint = /^\/api\/([a-z-]+)(?:\/|$)/.exec(path)?.[1] ?? "asset";
        diagnostics.push({
          role,
          kind: "http-error",
          endpoint,
          status: response.status(),
        });
      }
    });

    await page.goto(origin);
    await heading(page, "Sign in to Workflow Studio").waitFor();
    await button(page, "Switch fixture identity").click();
    const dialog = page.getByRole("dialog", {
      name: "Switch synthetic identity",
    });
    await dialog.getByLabel("Fixture access code").fill(codes[role]);
    await button(dialog, "Use fixture identity").click();
    await dialog.waitFor({ state: "hidden" });
    assert.equal(await page.locator(".identity-label").innerText(), role);
    await view(page, "Builder").waitFor();
    return page;
  }

  const analyst = await milestone("sign in as analyst", () =>
    signIn("analyst"),
  );
  const canvas = region(analyst, "Pricing review canvas");
  const palette = canvas.getByRole("complementary", {
    name: "Blocks you can add",
  });
  const inspector = canvas.getByRole("complementary", {
    name: "Block settings",
  });
  const selectBlock = (key) =>
    inspector
      .getByRole("button", {
        name: new RegExp("^" + blocks[key][1].split("?")[0]),
      })
      .click();
  const connect = async (from, to, port) => {
    await selectBlock(from);
    if (port)
      await inspector
        .getByLabel("From", { exact: true })
        .selectOption({ label: port });
    await inspector
      .getByLabel("To", { exact: true })
      .selectOption({ label: blocks[to][1] });
    await button(inspector, "Connect").click();
  };

  await milestone(
    "place six blocks and validate the empty-start graph",
    async () => {
      await view(analyst, "Builder").click();
      await button(analyst, "New workflow").click();
      const dialog = analyst.getByRole("dialog", { name: "New workflow" });
      await dialog
        .getByRole("radio", { name: "Pricing change review" })
        .check();
      await button(dialog, "Open pricing canvas").click();
      await canvas.getByText(/^The canvas is empty\./).waitFor();
      for (const [name] of Object.values(blocks))
        await button(palette, `Add ${name}`).click();
      await connect("condition", "inFlight", "Yes");
      await connect("condition", "rules", "No");
      await connect("inFlight", "rules");
      await connect("rules", "model");
      await connect("model", "review");
      await connect("review", "save");
      assert.equal(await canvas.locator(".react-flow__edge").count(), 6);
      await button(canvas, "Check with server").click();
      await text(canvas, "The server accepted this pricing review.").waitFor();
    },
  );

  await milestone(
    "see server refuse AI-to-save and remove the edge",
    async () => {
      await connect("model", "save");
      await button(canvas, "Check with server").click();
      await canvas
        .getByText(/The server found [0-9]+ problems?\. Fix the marked blocks/)
        .waitFor();
      await selectBlock("model");
      const refusal = inspector
        .getByRole("alert")
        .getByText(/Connect it to the Review only/);
      await refusal.waitFor();
      await button(inspector, `Remove connection to ${blocks.save[1]}`).click();
      await button(canvas, "Check with server").click();
      await text(canvas, "The server accepted this pricing review.").waitFor();
      assert.equal(await refusal.count(), 0);
      await button(canvas, "Save draft").click();
      await text(canvas, "Draft saved.").waitFor();
    },
  );

  const cases = region(analyst, "Example cases");
  const confirm = button(
    cases,
    "I have read the summary and it does what I meant",
  );
  const submit = button(cases, "Submit for activation");
  const choose = async (scope, name, option) => {
    await scope.getByRole("combobox", { name, exact: true }).click();
    await analyst.getByRole("option", { name: option, exact: true }).click();
  };
  const fieldset = (index) =>
    cases.getByRole("group", { name: `Case ${index + 1}`, exact: true });
  const runCases = () => button(cases, "Run cases").click();

  await milestone("author and pass three real pricing cases", async () => {
    for (const [index, item] of exampleCases.entries()) {
      const form = fieldset(index);
      await form.getByLabel("Name", { exact: true }).fill(item.name);
      await form
        .getByLabel("Requested price", { exact: true })
        .fill(item.price);
      await choose(form, "Price agreement change in flight", item.opa);
      await choose(form, "Reviewer's action", item.action);
      await choose(form, "Expected route", item.route);
      await choose(form, "Expected outcome", item.outcome);
    }
    await runCases();
    for (const item of exampleCases) {
      const row = resultRows(cases).filter({ hasText: item.name });
      await text(row, "Passed").waitFor();
      assert.match(
        await row.innerText(),
        new RegExp(`${item.outcome} \\(expected ${item.outcome}\\)`),
      );
    }
    assert.equal(await resultRows(cases).count(), 3);
    assert.equal(await submit.isDisabled(), true);
  });

  await milestone(
    "observe mismatched expectation fail and restore it",
    async () => {
      const first = resultRows(cases).filter({ hasText: exampleCases[0].name });
      await choose(fieldset(0), "Expected outcome", "Returned");
      await text(
        cases,
        "Cases changed. Run them again to update results.",
      ).waitFor();
      await runCases();
      await first.getByRole("cell", { name: /^Failed/ }).waitFor();
      await text(first, "Approved (expected Returned)").waitFor();
      assert.equal(await confirm.isDisabled(), true);
      assert.equal(await submit.isDisabled(), true);
      await choose(fieldset(0), "Expected outcome", "Approved");
      await runCases();
      await text(first, "Passed").waitFor();
    },
  );

  await milestone(
    "confirm summary and submit as analyst without activation",
    async () => {
      const summary = region(cases, "Plain-language summary");
      for (const name of [
        "What it reads",
        "What AI drafts",
        "Which rules apply",
        "Who decides",
        "What is saved",
        "Access it needs",
      ]) {
        await heading(summary, name).waitFor();
      }
      assert.equal(await summary.locator("details").count(), 6);
      await confirm.click();
      await cases.getByText(/Summary confirmed by analyst/).waitFor();
      await submit.click();
      const release = region(analyst, "Release for activation");
      await text(release, "Submitted, waiting for activation").waitFor();
      assert.equal(await button(release, "Activate").count(), 0);
    },
  );

  const activatedVersion = await milestone(
    "inspect and activate the exact submitted release as release owner",
    async () => {
      const owner = await signIn("release-owner");
      await owner.goto(`${origin}/#/workflows/${workflow}`);
      const release = region(owner, "Release for activation");
      await text(release, "Submitted, waiting for activation").waitFor();
      await release.getByText(/Summary confirmed by analyst/).waitFor();
      await region(release, "Plain-language summary").waitFor();
      assert.equal(
        await resultRows(release).filter({ hasText: "Passed" }).count(),
        3,
      );
      await button(release, "Activate").click();
      await text(release, "Active").waitFor();
      await release.getByText(/release-owner at /).waitFor();
      const version = await release
        .locator(".pricing-governance dd")
        .first()
        .innerText();
      assert.match(version, /^[1-9][0-9]*$/);
      return version;
    },
  );

  const requester = await milestone("sign in separately as requester", () =>
    signIn("requester"),
  );
  const reviewer = await milestone("sign in separately as reviewer", () =>
    signIn("reviewer"),
  );
  await requester.goto(`${origin}/#/workflows/${workflow}`);
  const request = region(requester, "Pricing request");
  const requestStatus = region(request, "Pricing request status");
  const reviewInbox = region(reviewer, "Review inbox");
  const packetList = reviewer.getByRole("navigation", {
    name: "Review packets",
  });
  const packet = reviewer.getByRole("article", {
    name: "Selected review packet",
  });
  const liveCases = [
    {
      price: "120.00",
      opa: "none",
      finding: "Meets both references",
      decision: "Approve packet",
      recorded: "Approval recorded",
      status: "Approved",
      reason: "The request meets both fictional references.",
    },
    {
      price: "105.00",
      opa: "in_flight",
      finding: "Return · OPA in flight",
      decision: "Return",
      recorded: "Return recorded",
      status: "Returned",
      reason: returnReason,
    },
  ];
  const runs = [];

  for (const item of liveCases) {
    await milestone(
      `submit, independently review and see request ${item.status.toLowerCase()}`,
      async () => {
        await request.getByLabel("Requested price (USD)").fill(item.price);
        await request.getByLabel("OPA status").selectOption(item.opa);
        await button(request, "Submit pricing request").click();
        await heading(requestStatus, "Awaiting review").waitFor();
        const current = /Case (ACR-[0-9]+) · Run (run_[a-f0-9]{24})/.exec(
          await requestStatus.innerText(),
        );
        assert.ok(current);
        runs.push({ caseId: current[1], runId: current[2] });

        await button(reviewInbox, "Refresh reviews").click();
        const pending = packetList
          .getByRole("button")
          .filter({ hasText: workflow })
          .filter({ hasText: "Pending" });
        await pending.click();
        await packet
          .getByText(item.finding, { exact: false })
          .first()
          .waitFor();
        await text(packet, "AI draft").waitFor();
        const exactFields = packet.getByLabel(
          "Exact packet fields and origins",
        );
        if (!(await exactFields.isVisible())) {
          await text(packet, "Exact field values and origins").click();
        }
        await exactFields.filter({ hasText: current[1] }).waitFor();
        await packet.getByLabel("Decision reason").fill(item.reason);
        await button(packet, item.decision).click();
        await heading(packet, item.recorded).waitFor();

        await button(requestStatus, "Refresh status").click();
        await heading(requestStatus, item.status).waitFor({ timeout: 20_000 });
        if (item.status === "Returned") {
          await requestStatus
            .getByText(item.reason, { exact: false })
            .waitFor();
        } else {
          await button(requestStatus, "Start a new request").click();
        }
      },
    );
  }
  assert.notEqual(runs[0].caseId, runs[1].caseId);
  assert.notEqual(runs[0].runId, runs[1].runId);

  await milestone("inspect both frozen histories as analyst", async () => {
    await view(analyst, "Run history").click();
    for (const [index, run] of runs.entries()) {
      const approved = index === 0;
      const entry = analyst
        .locator(".history-row")
        .filter({ hasText: run.runId });
      await entry.click();
      const history = region(analyst, "Pricing step history");
      await heading(history, blocks.save[1]).waitFor();
      const recordedSteps = history.locator("[data-pricing-step]");
      await recordedSteps.nth(5).waitFor();
      assert.equal(await recordedSteps.count(), 6);
      await history.getByText(/Workflow version [0-9]+/).waitFor();
      await step(history, "condition")
        .getByText(approved ? /Branch no/ : /Branch yes/)
        .waitFor();
      await text(
        step(history, "inFlight"),
        approved ? "Skipped by branch" : "Completed",
      ).waitFor();
      const rules = step(history, "rules");
      await rules
        .getByText(/Source revision.*Case generation.*Source as of/)
        .waitFor();
      await rules
        .getByText(approved ? /Route for approval/ : /Return for changes/)
        .waitFor();
      const model = step(history, "model");
      await model
        .getByText(
          /Model status candidate.*Requested model scripted.*Served model scripted/,
        )
        .waitFor();
      await text(model, "AI draft").waitFor();
      await step(history, "review")
        .getByText(/Reviewed by reviewer/)
        .waitFor();
      await text(
        step(history, "save"),
        approved ? "Completed" : "Not reached",
      ).waitFor();
      if (!approved)
        await history.getByText(returnReason, { exact: false }).waitFor();
      const result = region(analyst, "Saved result");
      if (approved) {
        await text(result, "Review approved").waitFor();
        assert.equal(await text(result, "AI draft").count(), 0);
        assert.equal(await text(result, "ai_summary").count(), 0);
      } else {
        await text(
          result,
          "The reviewer rejected this proposal. No result was saved.",
        ).waitFor();
      }
    }
  });

  await milestone(
    "download the activated Python project as developer",
    async () => {
      const developer = await signIn("developer");
      await view(developer, "API & SDK").click();
      const integration = region(developer, "Integrate this workflow");
      await integration
        .getByRole("combobox", { name: "Integration release" })
        .click();
      await developer
        .getByRole("option", {
          name: `Version ${activatedVersion}`,
          exact: true,
        })
        .click();
      await integration
        .getByRole("combobox", { name: "Project language" })
        .click();
      await developer
        .getByRole("option", { name: "Python", exact: true })
        .click();
      const [archive] = await Promise.all([
        developer.waitForEvent("download"),
        button(integration, "Download project").click(),
      ]);
      try {
        assert.equal(
          archive.suggestedFilename(),
          `${workflow}-v${activatedVersion}-python.zip`,
        );
        assert.equal(await archive.failure(), null);
        if (archivePath) {
          const downloaded = await archive.path();
          stage = "retain the exact downloaded ZIP";
          copyFileSync(
            downloaded,
            archiveDestination(archivePath),
            constants.COPYFILE_EXCL,
          );
          archiveRetained = true;
        }
      } finally {
        await archive.delete();
      }
    },
  );

  await milestone(
    "verify no unexpected browser or transport failures",
    async () => {
      assert.deepEqual(
        diagnostics.filter(({ kind }) => kind !== "console-warning"),
        [],
      );
    },
  );
} catch (error) {
  const frame = String(error.stack).match(/pricing-rehearsal\.browser\.mjs:(\d+):(\d+)/);
  if (frame) diagnostics.push({ kind: "driver-location", line: Number(frame[1]) });
  // Keep action error text private because a timeout can mention the typed code.
  process.exitCode = 1;
} finally {
  if (browser)
    await browser.close().catch(() => {
      process.exitCode = 1;
    });
  console.log(
    JSON.stringify({
      passed,
      failedAt: process.exitCode ? stage : null,
      diagnostics,
      archiveRetained,
    }),
  );
}
