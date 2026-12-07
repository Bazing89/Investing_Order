import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { EmbeddingMap as EmbeddingMapData } from "../api/embeddings";
import type { User } from "../api/auth";
import { NavigationRail } from "../components/layout/NavigationRail";
import { buildTraces, EmbeddingMap, wrapPreview } from "../components/analytics/EmbeddingMap";
import { AnalyticsPage } from "../pages/AnalyticsPage";
import { WorkspaceStateProvider } from "../workspace/WorkspaceState";

import plotly from "./plotlyMock";
const hook = vi.hoisted(() => ({ result: vi.fn() }));
const auth = vi.hoisted(() => ({ role: "admin" as string | null }));
vi.mock("../auth/AuthContext", () => ({ useAuth: () => ({ user: { user_id: "u", role: auth.role } }) }));
vi.mock("../hooks/useEmbeddingMap", () => ({ useEmbeddingMap: hook.result }));
vi.mock("../hooks/useChatAnalytics", () => ({ useChatAnalytics: () => ({ data: null, isLoading: false, error: null, reload: vi.fn() }) }));

const person = (role: string | null): User => ({ user_id: "u", email: "a@b.c", name: "A", role, date_created: "2026-11-01" });
const map: EmbeddingMapData = {
  truncated: false,
  group_by: "employee",
  points: [
    { id: 1, x: 0, y: 1, z: 2, category: "Bob Reynolds", text_preview: "Soft clay by the river" },
    { id: 2, x: 1, y: 1, z: 1, category: "Ana Ortiz", text_preview: "Piles <40 ft>" },
    { id: 3, x: 2, y: 0, z: 1, category: "Bob Reynolds", text_preview: "No-go on the bid" },
  ],
};
const state = (data: EmbeddingMapData | null, extra = {}) => ({ data, isLoading: false, progress: null, error: null, generate: vi.fn(), ...extra });

describe("embedding map", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    auth.role = "admin";
    hook.result.mockReturnValue(state(map));
  });

  it("plots one dark trace per employee", async () => {
    render(<EmbeddingMap />);
    await waitFor(() => expect(plotly.react).toHaveBeenCalled());
    const [, traces, layout] = plotly.react.mock.calls[0] as unknown as [unknown, ReturnType<typeof buildTraces>, Record<string, unknown>];
    expect(traces.map(t => t.name)).toEqual(["Ana Ortiz", "Bob Reynolds"]);
    expect(traces[1].x).toEqual([0, 2]);
    expect(traces.every(t => t.type === "scatter3d")).toBe(true);
    expect(layout.paper_bgcolor).toBe("#111111");
    expect(screen.getByText("3 chunks · 2 employees")).toBeInTheDocument();
  });

  it("gives every persona its own colour, even past the palette", () => {
    const many = Array.from({ length: 40 }, (_, i) => ({ id: i, x: 0, y: 0, z: 0, category: `Persona ${String(i).padStart(2, "0")}`, text_preview: "" }));
    const colors = buildTraces(many).map(t => (t.marker as { color: string }).color);
    expect(new Set(colors).size).toBe(40);
    expect(colors[0]).toBe("#636efa");
  });

  it("escapes and wraps hover previews", () => {
    expect(wrapPreview("Piles <40 ft>")).toBe("Piles &lt;40 ft&gt;");
    expect(wrapPreview("aaa bbb ccc", 7)).toBe("aaa bbb<br>ccc");
  });

  it("shows empty, loading and error states", () => {
    hook.result.mockReturnValue(state({ points: [], truncated: false, group_by: "employee" }));
    const { rerender } = render(<EmbeddingMap />);
    expect(screen.getByText(/No indexed documents yet/)).toBeInTheDocument();
    hook.result.mockReturnValue(state(null, { isLoading: true, progress: { stage: "layout", progress: 0.42 } }));
    rerender(<EmbeddingMap />);
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "42");
    expect(screen.getByText(/Laying out points/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Generating…" })).toBeDisabled();
    expect(screen.getByLabelText("Colour by")).toBeDisabled();
    hook.result.mockReturnValue(state(null, { error: "boom" }));
    rerender(<EmbeddingMap />);
    expect(screen.getByRole("alert")).toHaveTextContent("boom");
    expect(plotly.react).not.toHaveBeenCalled();
  });

  it("waits for Generate and sends the chosen grouping", () => {
    const generate = vi.fn();
    hook.result.mockReturnValue(state(null, { generate }));
    render(<EmbeddingMap />);
    expect(screen.getByText(/then press Generate/)).toBeInTheDocument();
    expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();
    expect(generate).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("Colour by"), { target: { value: "persona" } });
    fireEvent.click(screen.getByRole("button", { name: "Generate" }));
    expect(generate).toHaveBeenCalledWith("persona");
  });

  it("counts chunks, not points, when coloured by persona", async () => {
    hook.result.mockReturnValue(state({
      truncated: false,
      group_by: "persona",
      points: [
        { id: 1, x: 0, y: 0, z: 0, category: "Geotech Team", text_preview: "clay" },
        { id: 1, x: 0, y: 0, z: 0, category: "Bob", text_preview: "clay" },
        { id: 2, x: 1, y: 1, z: 1, category: "Geotech Team", text_preview: "piles" },
      ],
    }));
    render(<EmbeddingMap />);
    expect(screen.getByText("2 chunks · 2 personas")).toBeInTheDocument();
    await waitFor(() => expect(plotly.react).toHaveBeenCalled());
  });

  it("places the map last on admin Analytics without nested main landmarks", () => {
    render(<AnalyticsPage />);
    const main = screen.getByRole("main");
    const section = screen.getByRole("region", { name: "3D Embedding Map" });
    expect(main.lastElementChild).toBe(section);
    expect(within(section).getByRole("heading", { level: 2, name: "3D Embedding Map" })).toBeInTheDocument();
    expect(screen.getAllByRole("main")).toHaveLength(1);
    expect(screen.queryByText(/only available to administrators/)).not.toBeInTheDocument();
  });

  it.each(["user", "executive", null])("hides the map and never loads it for %s", role => {
    auth.role = role;
    render(<AnalyticsPage />);
    expect(screen.getByRole("heading", { name: "Your Analytics" })).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "3D Embedding Map" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Generate" })).not.toBeInTheDocument();
    expect(hook.result).not.toHaveBeenCalled();
  });

  it.each(["user", "admin", null])("keeps Analytics navigation and removes the standalone map tab for %s", role => {
    render(<WorkspaceStateProvider><NavigationRail page="analytics" user={person(role)} onLogout={vi.fn()} /></WorkspaceStateProvider>);
    expect(screen.getByRole("link", { name: "Analytics" })).toHaveAttribute("href", "#/analytics");
    expect(screen.getByRole("link", { name: "Analytics" })).toHaveAttribute("aria-current", "page");
    expect(screen.queryByRole("link", { name: "Embedding Map" })).not.toBeInTheDocument();
  });
});
