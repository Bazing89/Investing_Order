import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import type { Persona } from "../api/personas";
import { StarterQuestions } from "../components/chat/StarterQuestions";

const getSuggestedQuestions = vi.hoisted(() => vi.fn());
vi.mock("../api/personas", async original => ({ ...await original<typeof import("../api/personas")>(), getSuggestedQuestions }));
// one stable function, like the real hook returns between renders
const run = vi.hoisted(() => (operation: (token: string) => Promise<unknown>) => operation("token"));
vi.mock("../auth/useAuthenticatedApi", () => ({ useAuthenticatedOperation: () => run }));

afterEach(() => getSuggestedQuestions.mockReset());

// each test uses its own id: answers are kept per persona for the rest of the page's life
const persona = (id: number): Persona => ({
  id, name: "John Smith", kind: "individual", description: null, visibility: "public", published: true, ready: true,
  source_count: 3, indexed_count: 3, contributors: [], can_manage: false, can_review: false, can_share: false,
});

it("shows placeholders, then the persona's questions, and asks one on click", async () => {
  getSuggestedQuestions.mockResolvedValue({ questions: ["What did John learn from Del Norte?", "How does John scope borings?"] });
  const onAsk = vi.fn();
  render(<StarterQuestions persona={persona(1)} onAsk={onAsk} />);
  expect(screen.getByLabelText("Loading suggested questions")).toBeInTheDocument();
  expect(screen.getByText("Preparing suggested questions…")).toBeInTheDocument();

  const first = await screen.findByRole("button", { name: /What did John learn from Del Norte\?/ });
  expect(getSuggestedQuestions).toHaveBeenCalledWith("token", 1);
  expect(screen.getByText("Suggested questions to get started")).toBeInTheDocument();
  expect(screen.getAllByRole("button")).toHaveLength(2);
  await userEvent.click(first);
  expect(onAsk).toHaveBeenCalledWith("What did John learn from Del Norte?");
});

it("shows nothing when the persona has no questions, or they fail to load", async () => {
  getSuggestedQuestions.mockResolvedValueOnce({ questions: [] });
  const { container, unmount } = render(<StarterQuestions persona={persona(2)} onAsk={vi.fn()} />);
  await vi.waitFor(() => expect(container).toBeEmptyDOMElement());
  unmount();

  getSuggestedQuestions.mockRejectedValueOnce(new Error("Azure is down"));
  const failed = render(<StarterQuestions persona={persona(3)} onAsk={vi.fn()} />);
  await vi.waitFor(() => expect(failed.container).toBeEmptyDOMElement());
});

it("remembers a persona's questions instead of asking again", async () => {
  getSuggestedQuestions.mockResolvedValue({ questions: ["Why piles?"] });
  const { unmount } = render(<StarterQuestions persona={persona(4)} onAsk={vi.fn()} />);
  await screen.findByRole("button", { name: /Why piles\?/ });
  unmount();

  render(<StarterQuestions persona={persona(4)} onAsk={vi.fn()} />);
  expect(screen.getByRole("button", { name: /Why piles\?/ })).toBeInTheDocument();
  expect(getSuggestedQuestions).toHaveBeenCalledTimes(1);
});

it("asks again next time when a persona had none, since that can be a passing failure", async () => {
  getSuggestedQuestions.mockResolvedValueOnce({ questions: [] }).mockResolvedValueOnce({ questions: ["Why piles?"] });
  const first = render(<StarterQuestions persona={persona(5)} onAsk={vi.fn()} />);
  await vi.waitFor(() => expect(first.container).toBeEmptyDOMElement());
  first.unmount();

  render(<StarterQuestions persona={persona(5)} onAsk={vi.fn()} />);
  expect(await screen.findByRole("button", { name: /Why piles\?/ })).toBeInTheDocument();
  expect(getSuggestedQuestions).toHaveBeenCalledTimes(2);
});
