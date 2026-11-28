import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const ROOT = path.resolve(import.meta.dirname, "..");

test("monetization-i18n supports uz, ru, and en locales with all required keys", () => {
  const content = fs.readFileSync(path.join(ROOT, "lib", "monetization-i18n.ts"), "utf8");
  for (const locale of ["uz:", "ru:", "en:"]) {
    assert.ok(content.includes(locale), `Missing locale ${locale}`);
  }
  const requiredKeys = [
    "pricingTitle",
    "startTrial",
    "subscribeNow",
    "subscriptionTitle",
    "paymentHistory",
    "referralTitle",
    "adminTitle",
    "refundAction",
    "expireSweep",
  ];
  for (const key of requiredKeys) {
    assert.ok(content.includes(`${key}:`), `Missing translation key ${key}`);
  }
});

test("Phase 10 frontend pages and API helpers exist and enforce auth headers", () => {
  const pages = [
    "app/pricing/page.tsx",
    "app/student/subscription/page.tsx",
    "app/admin/monetization/page.tsx",
    "app/advanced-labs/page.tsx",
    "app/(auth)/login/page.tsx",
  ];
  for (const rel of pages) {
    assert.ok(fs.existsSync(path.join(ROOT, rel)), `Missing page ${rel}`);
  }

  const apiTs = fs.readFileSync(path.join(ROOT, "lib", "api.ts"), "utf8");
  const expectedEndpoints = [
    "/api/v1/monetization/plans",
    "/api/v1/monetization/subscription",
    "/api/v1/monetization/trial/start",
    "/api/v1/monetization/checkout",
    "/api/v1/monetization/subscription/cancel",
    "/api/v1/monetization/payments",
    "/api/v1/monetization/referrals/dashboard",
    "/api/v1/admin/monetization/analytics",
    "/api/v1/admin/monetization/subscriptions/expire-sweep",
  ];
  for (const ep of expectedEndpoints) {
    assert.ok(apiTs.includes(ep), `Missing API endpoint helper for ${ep}`);
  }
  assert.ok(apiTs.includes("Authorization: `Bearer ${accessToken}`"), "API helpers must send Bearer token");
});


test("UX/UI redesign removes dev UI kit & technical badges from main user flows and fixes dead sidebar routes", () => {
  const home = fs.readFileSync(path.join(ROOT, "app", "page.tsx"), "utf8");
  assert.ok(!home.includes("Design Tokens"), "Home page must not render Design Tokens");
  assert.ok(!home.includes("FoundationPage"), "Home page must not render FoundationPage");

  assert.ok(fs.existsSync(path.join(ROOT, "app", "dev", "ui-kit", "page.tsx")), "Missing dev ui-kit page");
  assert.ok(fs.existsSync(path.join(ROOT, "app", "instructor", "page.tsx")), "Missing instructor dashboard page");

  const header = fs.readFileSync(path.join(ROOT, "components", "layout", "header.tsx"), "utf8");
  assert.ok(!header.includes("FastAPI v1"), "Header must not show FastAPI v1 badge");
  assert.ok(!header.includes("RBAC Faol"), "Header must not show RBAC Faol badge");

  const sidebar = fs.readFileSync(path.join(ROOT, "components", "layout", "sidebar.tsx"), "utf8");
  for (const deadRoute of ["/assignments", "/certificates", "/community", "/settings"]) {
    assert.ok(!sidebar.includes(`"${deadRoute}"`), `Sidebar must not link to non-existent route ${deadRoute}`);
  }
});


test("Visual design assets and fallback components exist", () => {
  const courseSvgs = [
    "network-fundamentals.svg",
    "linux-administration.svg",
    "python-cybersecurity.svg",
    "web-security.svg",
    "penetration-testing.svg",
    "soc-analyst.svg",
    "digital-forensics.svg",
    "cloud-security.svg",
    "default-cyber.svg",
  ];
  for (const file of courseSvgs) {
    const p = path.join(ROOT, "public", "images", "courses", file);
    assert.ok(fs.existsSync(p), `Missing course SVG ${file}`);
    assert.ok(fs.readFileSync(p, "utf8").includes("<svg"), `Invalid SVG ${file}`);
  }

  const labSvgs = [
    "linux-terminal.svg",
    "network-scanning.svg",
    "web-pentest.svg",
    "digital-forensics.svg",
    "docker-env.svg",
    "virtual-machine.svg",
  ];
  for (const file of labSvgs) {
    const p = path.join(ROOT, "public", "images", "labs", file);
    assert.ok(fs.existsSync(p), `Missing lab SVG ${file}`);
  }

  const cover = fs.readFileSync(path.join(ROOT, "components", "visuals", "course-cover.tsx"), "utf8");
  assert.ok(cover.includes('loading="lazy"'), "CourseCover must use lazy loading");
  assert.ok(cover.includes("default-cyber.svg"), "CourseCover must have fallback asset");
});
