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
const { dayTheme, readableAccent } = require("../src/constants/day-theme.ts");
const { colors } = dayTheme;
function luminance(hex) {
  const [r, g, b] = hex
    .slice(1)
    .match(/../g)
    .map((v) => parseInt(v, 16) / 255)
    .map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return r * 0.2126 + g * 0.7152 + b * 0.0722;
}
function contrast(a, b) {
  const [lighter, darker] = [luminance(a), luminance(b)].sort((a, b) => b - a);
  return (lighter + 0.05) / (darker + 0.05);
}
test("day-mode text and feedback pairs meet AA for normal-size text", () => {
  const pairs = [
    [colors.textPrimary, colors.canvas],
    [colors.textSecondary, colors.surface],
    [colors.textSecondary, colors.surfaceHover],
    [colors.textPrimary, colors.brandSoft],
    [colors.brandText, colors.canvas],
    [colors.hsaText, colors.canvas],
    [colors.buckets.roth, colors.canvas],
    [colors.buckets.brokerage, colors.canvas],
    [colors.buckets.education, colors.canvas],
    [colors.dangerText, colors.dangerSoft],
    [colors.infoText, colors.infoSoft],
    [colors.warningText, colors.warningSoft],
    [colors.textPrimary, colors.brand],
  ];
  for (const [foreground, background] of pairs)
    assert.ok(
      contrast(foreground, background) >= 4.5,
      `${foreground} on ${background}`,
    );
});
test("chart accents use readable companion colors when rendered as text", () => {
  for (const fill of [
    colors.brand,
    colors.brandHover,
    colors.buckets.hsa,
    colors.danger,
  ]) {
    assert.ok(contrast(readableAccent(fill), colors.canvas) >= 4.5);
  }
  assert.notEqual(colors.buckets.roth, colors.buckets.hsa);
  assert.equal(readableAccent(colors.textPrimary), colors.textPrimary);
});
