const ts = require("typescript");
require.extensions[".ts"] = (mod, file) =>
  mod._compile(
    ts.transpileModule(require("fs").readFileSync(file, "utf8"), {
      compilerOptions: { module: ts.ModuleKind.CommonJS },
    }).outputText,
    file,
  );
const { test } = require("node:test");
const assert = require("node:assert/strict");
const {
  resendSecondsRemaining,
  passwordFeedback,
  authRequestFeedback,
} = require("../src/lib/auth-feedback.ts");

test("email resend cooldown rounds up and releases exactly after 60 seconds", () => {
  assert.equal(resendSecondsRemaining(0, 100000), 0);
  assert.equal(resendSecondsRemaining(100000, 100000), 60);
  assert.equal(resendSecondsRemaining(100000, 159001), 1);
  assert.equal(resendSecondsRemaining(100000, 160000), 0);
  assert.equal(resendSecondsRemaining(100000, 200000), 0);
  assert.equal(resendSecondsRemaining(100000, 90000), 60);
});

test("email rate limits explain failed delivery without promising recovery in 60 seconds", () => {
  for (const error of [
    { code: "over_email_send_rate_limit", status: 429 },
    new Error("email rate limit exceeded"),
  ]) {
    const result = authRequestFeedback(error);
    assert.equal(result.rateLimited, true);
    assert.match(result.message, /sending limit/);
    assert.match(result.message, /does not mean.*recovered/);
  }
});

test("request throttling and unauthorized email delivery have distinct guidance", () => {
  assert.equal(authRequestFeedback({ status: 429 }).rateLimited, true);
  assert.match(
    authRequestFeedback({ code: "over_request_rate_limit" }).message,
    /few minutes/,
  );
  const unauthorized = authRequestFeedback({
    code: "email_address_not_authorized",
  });
  assert.equal(unauthorized.rateLimited, false);
  assert.match(unauthorized.message, /administrator/);
  assert.match(authRequestFeedback(null).message, /connection/);
  assert.equal(
    authRequestFeedback(new Error("Open a valid recovery link first.")).message,
    "Open a valid recovery link first.",
  );
});

test("password feedback separates minimum length from a strength guarantee", () => {
  assert.match(passwordFeedback("short"), /12/);
  assert.match(passwordFeedback("a".repeat(12)), /16/);
  assert.match(passwordFeedback("a".repeat(16)), /does not establish strength/);
});
