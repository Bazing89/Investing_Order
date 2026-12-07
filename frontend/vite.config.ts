import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    maxWorkers: 4,
    // jsdom cannot render WebGL. Exercise the chart integration with a test renderer.
    alias: { "plotly.js-gl3d-dist-min": "/src/tests/plotlyMock.ts" },
    setupFiles: ["./src/tests/setup.ts"],
    // tests render dates in the local time zone, so pin it to UTC on any machine or CI runner.
    // vitest sets this before the test workers start (no process.env here, it needs node types)
    env: { TZ: "UTC" },
  },
});
