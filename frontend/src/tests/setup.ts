import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach, beforeEach, vi } from "vitest";

beforeEach(() => {
  sessionStorage.clear();
});

// Unmount rendered components between tests (automatic only with vitest globals).
afterEach(cleanup);
afterEach(() => vi.unstubAllEnvs());
