const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const server = require("node:child_process").spawn(
  "python",
  ["-m", "server", "--port", "8497", "--db", ":memory:"],
  { env: { ...process.env, ROBOFIGHT_TEACHER_KEY: "local-browser-test" } },
);
server.stderr.on("data", (d) => {
  if (!d.toString().startsWith("INFO")) console.log(d.toString().slice(-400));
});
(async () => {
  const b = await chromium.launch({
    channel:
      process.platform === "win32"
        ? "msedge"
        : process.env.CI
          ? "chrome"
          : undefined,
    args: ["--enable-unsafe-swiftshader"],
  });
  try {
    const errors = [];
    const p = await b.newPage({ viewport: { width: 390, height: 844 } });
    p.setDefaultTimeout(30000);
    p.on("pageerror", (err) => {
      errors.push(err.message);
      console.error(err.message);
    });
    p.on("response", (r) => {
      if (r.status() >= 400) console.error(r.status(), r.url());
    });
    const shot = async (n) => {
      await p.waitForTimeout(500);
      if (process.env.RF_SHOTS)
        await p.screenshot({
          path: "../" + n + ".jpg",
          quality: 80,
          fullPage: true,
        });
      assert(
        await p.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth + 1,
        ),
        n,
      );
    };
    const click = (a) =>
      p
        .locator('[data-a="' + a + '"]')
        .first()
        .click();
    for (let n = 0; n < 60; n++) {
      if (
        await fetch("http://127.0.0.1:8497/api/health")
          .then((r) => r.ok)
          .catch(() => false)
      )
        break;
      await p.waitForTimeout(250);
    }
    await p.goto("http://127.0.0.1:8497");
    await click("register");
    await p.fill("[name=username]", "Pip" + Date.now());
    await p.fill("[name=password]", "12345678");
    await p.click("#auth button.primary");
    await p.waitForSelector("#game canvas");
    await shot("newintro");
    await click("run");
    await click("editRoute");
    await click("run");
    await click("editRoute");
    assert.equal(
      await p.locator(".CodeMirror-code .CodeMirror-line").count(),
      2,
    );
    for (let j = 0; j < 2; j++) {
      await click("insert:0");
      await click("run");
      await p.waitForSelector("#seek");
      if (j) await p.selectOption("#Tempo", "4");
      await p.waitForSelector(j ? '#feedback [data-a="nav:home"]' : '#feedback [data-a="nav:story"]');
      console.log(await p.innerText("#feedback"));
      await p.click("#feedback button");
    }
    await p.waitForSelector("#hero canvas");
    for (const width of [360, 390, 768, 1440]) {
      await p.setViewportSize({ width, height: 844 });
      await shot("hub" + width);
    }
    await click("path:rank");
    await click("close");
    await click("quick");
    await p.waitForSelector("#seek");
    await click("nav:garage");
    await click("preview:jet");
    await shot("sample");
    await click("close");
    await click("nav:home");
    await p.reload();
    await p.waitForSelector("#hero canvas");
    await click("nav:account");
    await click("nav:tutorial");
    await click("insert:0");
    await click("run");
    await p.waitForSelector('[data-a="nav:tutorialFight"]');
    await click("nav:home");
    await p.waitForSelector("#hero canvas");
    assert.deepEqual(errors, []);
  } finally {
    await b.close();
  }
})()
  .catch((err) => {
    console.error(err.message);
    process.exitCode = 1;
  })
  .finally(() => server.kill());
