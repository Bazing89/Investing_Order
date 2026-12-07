import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import { PersonaPicker } from "../components/personas/PersonaPicker";
import { WorkspaceStateProvider } from "../workspace/WorkspaceState";

const session = vi.hoisted(() => ({ value: { personaLocked: false, chatPersona: null as number | null } }));
vi.mock("../workspace/ChatSession", () => ({ useChatSession: () => session.value }));

vi.mock("../hooks/usePersonas", () => ({ usePersonas: () => ({ personas: [{ id: 11, name: "Geotechnical Engineering Guide", published: true, kind: "team" }], loading: false, error: null, reload: vi.fn() }) }));

beforeEach(() => { session.value = { personaLocked: false, chatPersona: null }; });

const picker = () => render(<WorkspaceStateProvider><PersonaPicker /></WorkspaceStateProvider>);

it("fixes the persona once the chat has messages", async () => {
  session.value = { personaLocked: true, chatPersona: 11 };
  picker();
  const trigger = screen.getByRole("button", { name: /Geotechnical Engineering Guide/ });
  expect(trigger).toBeDisabled();
  expect(screen.getByText(/start a new chat to switch/)).toBeInTheDocument();
  await userEvent.setup().click(trigger);
  expect(screen.queryByRole("searchbox", { name: "Search personas" })).not.toBeInTheDocument();
});

it("keeps an unavailable saved persona distinct from all documents", () => {
  session.value = { personaLocked: true, chatPersona: 99 };
  picker();
  expect(screen.getByRole("button", { name: /Persona unavailable/ })).toBeDisabled();
  expect(screen.queryByRole("button", { name: /All documents/ })).not.toBeInTheDocument();
});
