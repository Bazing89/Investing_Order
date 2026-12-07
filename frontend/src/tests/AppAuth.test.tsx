import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
import App from "../App";
const userData = { user_id: "1", name: "Jamie Example", email: "jamie@example.com", role: "user", date_created: "2026-01-01" };
const json = (data: unknown, status = 200) => new Response(JSON.stringify(data), { status });
const personas = [
  { id: 11, name: "Structural Engineering Guide", description: "Foundations", kind: "team", published: true, source_count: 2, indexed_count: 2, contributors: [] },
  { id: 22, name: "Geotechnical Engineering Guide", description: "Ground investigations", kind: "team", published: true, source_count: 1, indexed_count: 1, contributors: [] },
  { id: 33, name: "Civil Engineering Guide", description: "Stormwater", kind: "individual", published: true, source_count: 3, indexed_count: 3, contributors: [] },
];
let rejected = false;
beforeEach(() => {
  const interview = { user_id: "1", interview_id: "abc", confirmed_at: null, status: "in_progress", answer_mode: "unstarted", next_question: "Tell me about a project handover.", current_topic: 0, topics: ["Project handover"], turns: [] };
  let started = false;
  sessionStorage.clear(); rejected = false; window.location.hash = "#/chat"; vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    if (url.endsWith("/api/auth/login")) return json({ access_token: "test-token" });
    if (url.endsWith("/api/auth/register")) return json(userData, 201);
    if (url.endsWith("/api/users/me")) return rejected ? json({ detail: "Invalid token" }, 401) : json(userData);
    if (url.endsWith("/api/interviews/topics")) return json([{ role: "Director", topics: interview.topics }]);
    if (url.endsWith("/api/interviews/profile")) return json({ full_name: "Jamie Example", title: "Project Manager", discipline: null, office: null });
    if (url.endsWith("/api/interviews")) { started = true; return json(interview, 201); }
    if (url.endsWith("/api/interviews/abc")) return json(interview);
    if (url.includes("/api/interviews?limit=")) return json({ items: started ? [interview] : [] });
    if (url.endsWith("/api/personas")) return json(personas);
    if (url.endsWith("/api/projects")) return json([]);
    if (url.includes("/api/chats?")) return json({ items: [], next_cursor: null });
    if (url.includes("/api/documents")) return json([]);
    if (url.endsWith("/api/knowledge-assessments/current")) return json({ state: "not_checked", eligible: 0, pending: 0, failed: 0, unavailable: 0, analyzed: 0, result: null, scope_label: "Your documents" });
    throw new Error(`Unexpected feature request ${url}`);
  }));
});
afterEach(() => vi.unstubAllGlobals());
it.each(["1", "another-user"])("keeps drafts through a restore outage and isolates the verified account %s", async (userId) => {
  const draft = JSON.stringify({ interviewId: "abc", turn: 0, text: "Exact unsent answer\nwith a second line." });
  sessionStorage.setItem("langan.accessToken", "saved");
  sessionStorage.setItem("langan.interviewDraft.1", draft);
  window.location.hash = "#/interview?step=interview&interview=abc";
  const fallback = vi.mocked(fetch).getMockImplementation()!;
  let offline = true;
  vi.mocked(fetch).mockImplementation(async (url, options) => {
    if (String(url).endsWith("/api/users/me")) return offline ? json({}, 503) : json({ ...userData, user_id: userId });
    if (String(url).endsWith("/api/interviews/abc")) return json({ user_id: userId, interview_id: "abc", confirmed_at: null,
      status: "in_progress", answer_mode: "agent", next_question: "Tell me about a project handover.", current_topic: 0, topics: ["Project handover"], turns: [] });
    return fallback(url, options);
  });
  const u = userEvent.setup();
  render(<App />);
  await screen.findByText(/Unable to verify your session/);
  expect(screen.queryByRole("textbox", { name: "Interview response" })).not.toBeInTheDocument();
  expect(sessionStorage.getItem("langan.interviewDraft.1")).toBe(draft);
  expect(sessionStorage.getItem("langan.accessToken")).toBe("saved");
  offline = false;
  await u.click(screen.getByRole("button", { name: "Try again" }));
  expect(await screen.findByRole("textbox", { name: "Interview response" })).toHaveValue(userId === "1" ? JSON.parse(draft).text : "");
});
it("sends real persona IDs and starts a fresh chat when switching same-name personas", async () => {
  sessionStorage.setItem("langan.accessToken", "saved");
  const fallback = vi.mocked(fetch).getMockImplementation()!;
  const requests: Record<string, unknown>[] = [];
  vi.mocked(fetch).mockImplementation(async (url, options) => {
    const path = String(url);
    if (path.endsWith("/api/personas")) return json([
      { ...personas[0], name: "Same name" }, { ...personas[1], name: "Same name" },
    ]);
    if (path.endsWith("/api/chat")) {
      requests.push(JSON.parse(String(options?.body)));
      return new Response('data: {"type":"token","content":"Reply"}\n\ndata: {"type":"done"}\n\n');
    }
    return fallback(url, options);
  });
  const user = userEvent.setup();
  render(<App />);
  await user.click(await screen.findByRole("link", { name: "Persona Library" }));
  await user.click((await screen.findAllByRole("button", { name: "Open in Chat" }))[0]);
  await user.type(screen.getByRole("textbox", { name: "Message" }), "First question");
  await user.click(screen.getByRole("button", { name: "Send" }));
  await screen.findByText("Reply");
  expect(requests[0]).toMatchObject({ persona_id: 11 });
  expect(requests[0]).not.toHaveProperty("persona");
  expect(screen.getByRole("button", { name: /Same name/ })).toBeDisabled();
  await user.click(screen.getByRole("link", { name: "Persona Library" }));
  await user.click((await screen.findAllByRole("button", { name: "Open in Chat" }))[1]);
  await user.type(screen.getByRole("textbox", { name: "Message" }), "Second question");
  await user.click(screen.getByRole("button", { name: "Send" }));
  await waitFor(() => expect(requests).toHaveLength(2));
  expect(requests[1].persona_id).toBe(22);
  expect(requests[1].conversation_id).not.toBe(requests[0].conversation_id);
});

it("connects local chat testing to streaming, saved history, and New chat", async () => {
  sessionStorage.setItem("langan.accessToken", "saved");
  const saved = { id: "saved-chat", title: "Failed question", messages: [
    { role: "user", content: "Failed question", status: "complete" },
    { role: "assistant", content: "", status: "error" },
  ] };
  const requests: Record<string, unknown>[] = [];
  vi.mocked(fetch).mockImplementation(async (url, options) => {
    const path = String(url);
    if (path.endsWith("/api/personas")) return json(personas);
    if (path.endsWith("/api/users/me")) return json(userData);
    if (path.endsWith("/api/projects")) return json([]);
    if (path.includes("/api/chats?")) return json({ items: [saved], next_cursor: null });
    if (path.endsWith("/api/chats/saved-chat")) return json(saved);
    if (path.endsWith("/api/chat")) {
      requests.push(JSON.parse(String(options?.body)));
      return new Response('data: {"type":"token","content":"Local reply"}\n\ndata: {"type":"done"}\n\n', {
        headers: { "Content-Type": "text/event-stream" },
      });
    }
    throw new Error(`Unexpected request ${path}`);
  });
  const u = userEvent.setup();
  render(<App />);
  await u.click(await screen.findByRole("button", { name: "Failed question" }));
  expect(await screen.findByText("Reply failed.")).toBeInTheDocument();
  await u.type(screen.getByRole("textbox", { name: "Message" }), "Try again");
  await u.click(screen.getByRole("button", { name: "Send" }));
  expect(await screen.findByText("Local reply")).toBeInTheDocument();
  expect(requests[0]).toMatchObject({ conversation_id: "saved-chat", messages: [
    { role: "user", content: "Failed question" }, { role: "user", content: "Try again" },
  ] });
  await u.click(screen.getByRole("button", { name: /New chat/ }));
  expect(screen.queryByText("Local reply")).not.toBeInTheDocument();
  await u.type(screen.getByRole("textbox", { name: "Message" }), "New question{Enter}");
  await screen.findByText("Local reply");
  expect(requests[1].conversation_id).not.toBe("saved-chat");
});
async function login(u: ReturnType<typeof userEvent.setup>) { await u.type(screen.getByLabelText("Email"), "jamie@example.com"); await u.type(screen.getByLabelText("Password"), "password123"); await u.click(screen.getByRole("button", { name: "Log in" })); }
it("registers through the auth client and returns to login", async () => {
  const u = userEvent.setup(); render(<App />); await u.click(screen.getByRole("button", { name: "Register" }));
  await u.type(screen.getByLabelText("Full name"), "Jamie Example"); await u.type(screen.getByLabelText("Email"), "jamie@example.com");
  await u.type(screen.getByLabelText("Password"), "password123"); await u.type(screen.getByLabelText("Confirm password"), "password123");
  await u.click(screen.getByRole("button", { name: "Create account" }));
  expect(await screen.findByRole("heading", { name: "Log in" })).toBeInTheDocument(); expect(screen.getByRole("status")).toHaveTextContent("Account created");
});
it("clears account UI on logout and protects history navigation", async () => {
  sessionStorage.setItem("langan.accessToken", "saved"); const u = userEvent.setup(); render(<App />);
  await u.type(await screen.findByRole("textbox", { name: "Message" }), "Private draft");
  await u.click(screen.getByRole("button", { name: "Account menu" })); await u.click(screen.getByRole("button", { name: "Log out" }));
  expect(await screen.findByRole("heading", { name: "Log in" })).toBeInTheDocument(); expect(sessionStorage.getItem("langan.accessToken")).toBeNull();
  window.location.hash = "#/personas"; await waitFor(() => expect(window.location.hash).toBe("#/login"));
  await login(u); await u.click(await screen.findByRole("link", { name: "Chat" }));
  expect(await screen.findByRole("textbox", { name: "Message" })).toHaveValue("");
});
it("expires rejected sessions on navigation", async () => {
  sessionStorage.setItem("langan.accessToken", "saved"); const u = userEvent.setup(); render(<App />);
  await screen.findByRole("button", { name: "Account menu" }); rejected = true;
  await u.click(screen.getByRole("link", { name: "Persona Library" }));
  expect(await screen.findByRole("heading", { name: "Log in" })).toBeInTheDocument();
  expect(screen.getByText("Your session expired. Please log in again.")).toBeInTheDocument();
});
it("rejects stored sessions before revealing protected screens", async () => {
  sessionStorage.setItem("langan.accessToken", "expired"); rejected = true; render(<App />);
  expect(screen.queryByRole("navigation", { name: "Main navigation" })).not.toBeInTheDocument();
  expect(await screen.findByRole("heading", { name: "Log in" })).toBeInTheDocument();
});
it("allows regular accounts to open Analytics directly and through navigation", async () => {
  sessionStorage.setItem("langan.accessToken", "saved"); window.location.hash = "#/analytics"; const u = userEvent.setup(); render(<App />);
  expect(await screen.findByRole("heading", { name: "Your Analytics" })).toBeInTheDocument();
  await u.click(screen.getByRole("link", { name: "Chat" }));
  await screen.findByRole("heading", { name: "Whose experience can help?" });
  await u.click(screen.getByRole("link", { name: "Analytics" }));
  expect(await screen.findByRole("heading", { name: "Your Analytics" })).toBeInTheDocument();
  await u.click(screen.getByRole("button", { name: "Account menu" })); expect(screen.getByLabelText("Appearance")).toBeInTheDocument();
});

it("preserves drafts and filters but resets the persona when leaving Chat", async () => {
  sessionStorage.setItem("langan.accessToken", "saved");
  const u = userEvent.setup(); render(<App />);
  await u.type(await screen.findByRole("textbox", { name: "Message" }), "Keep my question");
  await u.click(screen.getByRole("button", { name: /Choose a persona/ }));
  expect(screen.queryByRole("button", { name: "All documents" })).toBeNull();
  await u.click(screen.getByRole("button", { name: /Geotechnical Engineering Guide/ }));
  await u.click(screen.getByRole("button", { name: "Toggle chat sidebar" }));
  await u.click(screen.getByRole("link", { name: "Persona Library" }));
  await u.type(await screen.findByRole("searchbox", { name: "Search Persona Library" }), "stormwater");
  expect(screen.getAllByRole("heading", { level: 2 })).toHaveLength(1);
  await u.click(screen.getByRole("link", { name: "Chat" }));
  expect(await screen.findByRole("textbox", { name: "Message" })).toHaveValue("Keep my question");
  expect(screen.getByRole("button", { name: /Choose a persona/ })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Toggle chat sidebar" })).toHaveAttribute("aria-expanded", "false");
  await u.click(screen.getByRole("link", { name: "Persona Library" }));
  expect(await screen.findByRole("searchbox", { name: "Search Persona Library" })).toHaveValue("stormwater");
});

it("preserves interview response across pages and contribution steps", async () => {
  sessionStorage.setItem("langan.accessToken", "saved"); window.location.hash = "#/interview?step=interview";
  const u = userEvent.setup(); render(<App />);
  await u.selectOptions(await screen.findByLabelText("Role"), "Director");
  await u.click(screen.getByLabelText("Project handover"));
  await u.click(screen.getByRole("button", { name: "Start interview" }));
  await u.type(await screen.findByRole("textbox", { name: "Interview response" }), "My project lessons");
  await u.click(screen.getByRole("button", { name: /Review/ }));
  expect(await screen.findByRole("heading", { name: "Draft review" })).toBeInTheDocument();
  await u.click(screen.getByRole("button", { name: /Interview/ }));
  expect(await screen.findByRole("textbox", { name: "Interview response" })).toHaveValue("My project lessons");
  await u.click(screen.getByRole("link", { name: "Analytics" }));
  await screen.findByRole("heading", { name: "Your Analytics" });
  await u.click(screen.getByRole("link", { name: "My Knowledge" }));
  await u.click(await screen.findByRole("button", { name: /Interview/ }));
  expect(await screen.findByRole("textbox", { name: "Interview response" })).toHaveValue("My project lessons");
  expect(screen.getByText("Guided interview")).toBeInTheDocument();
});

it("restores the full contribution destination after login", async () => {
  window.location.hash = "#/interview?step=review";
  const u = userEvent.setup(); render(<App />);
  expect(screen.queryByRole("navigation", { name: "Main navigation" })).not.toBeInTheDocument();
  expect(window.location.hash).toBe("#/login");
  await login(u);
  expect(await screen.findByRole("heading", { name: "Draft review" })).toBeInTheDocument();
  expect(window.location.hash).toBe("#/interview?step=review");
  expect(screen.getByRole("button", { name: /Review/ })).toHaveAttribute("aria-current", "step");
});

it("selects Documents for the legacy document URL and clears workspace state between accounts", async () => {
  sessionStorage.setItem("langan.accessToken", "saved"); window.location.hash = "#/documents";
  const u = userEvent.setup(); render(<App />);
  await screen.findByRole("heading", { name: "Supporting documents", level: 1 });
  expect(screen.getByRole("button", { name: /Documents/ })).toHaveAttribute("aria-current", "step");
  await u.click(screen.getByRole("link", { name: "Persona Library" }));
  await u.type(await screen.findByRole("searchbox", { name: "Search Persona Library" }), "private filter");
  await u.click(screen.getByRole("link", { name: "Chat" }));
  await u.type(await screen.findByRole("textbox", { name: "Message" }), "Private draft");
  await u.click(screen.getByRole("button", { name: "Account menu" }));
  await u.click(screen.getByRole("button", { name: "Log out" }));
  await screen.findByRole("heading", { name: "Log in" });
  vi.mocked(fetch).mockImplementation(async url => {
    if (String(url).endsWith("/api/personas")) return json(personas);
    if (String(url).endsWith("/api/projects")) return json([]);
    if (String(url).includes("/api/chats?")) return json({ items: [], next_cursor: null });
    if (String(url).endsWith("/api/auth/login")) return json({ access_token: "second-token" });
    return json({ ...userData, user_id: "2", name: "Alex Example" });
  });
  await login(u);
  expect(await screen.findByRole("heading", { level: 1, name: /Alex/ })).toBeInTheDocument();
  await u.click(screen.getByRole("link", { name: "Chat" }));
  expect(await screen.findByRole("textbox", { name: "Message" })).toHaveValue("");
  expect(screen.getByRole("button", { name: /Choose a persona/ })).toBeInTheDocument();
  await u.click(screen.getByRole("link", { name: "Persona Library" }));
  expect(await screen.findByRole("searchbox", { name: "Search Persona Library" })).toHaveValue("");
});

it("contains keyboard focus in persona details and restores it when dismissed", async () => {
  sessionStorage.setItem("langan.accessToken", "saved"); window.location.hash = "#/personas";
  const u = userEvent.setup(); render(<App />);
  const trigger = (await screen.findAllByRole("button", { name: "View details" }))[0];
  await u.click(trigger);
  const close = screen.getByRole("button", { name: "Close persona details" });
  expect(close).toHaveFocus();
  await u.tab({ shift: true });
  expect(within(screen.getByRole("dialog")).getByRole("button", { name: "Open in Chat" })).toHaveFocus();
  await u.tab();
  expect(close).toHaveFocus();
  await u.keyboard("{Escape}");
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(trigger).toHaveFocus();
});

it("opens a Library persona once, then returns to an unselected Chat", async () => {
  sessionStorage.setItem("langan.accessToken", "saved"); window.location.hash = "#/personas";
  const u = userEvent.setup(); render(<App />);
  await u.click((await screen.findAllByRole("button", { name: "Open in Chat" }))[0]);
  expect(await screen.findByRole("button", { name: /Structural Engineering Guide/ })).toBeInTheDocument();
  await u.click(screen.getByRole("link", { name: "Analytics" }));
  await screen.findByRole("heading", { name: "Your Analytics" });
  await u.click(screen.getByRole("link", { name: "Chat" }));
  expect(await screen.findByRole("button", { name: /Choose a persona/ })).toBeInTheDocument();
  await u.click(screen.getByRole("button", { name: /Choose a persona/ }));
  await u.type(screen.getByRole("searchbox", { name: "Search personas" }), "no-match");
  await u.click(screen.getByRole("button", { name: "Clear search" }));
  expect(screen.getByRole("searchbox", { name: "Search personas" })).toHaveValue("");
  expect(screen.getByRole("searchbox", { name: "Search personas" })).toHaveFocus();
  await u.click(screen.getByRole("link", { name: "Akasha home" }));
  expect(await screen.findByRole("navigation", { name: "Workspace destinations" })).toBeInTheDocument();
  await u.click(screen.getByRole("link", { name: "Chat" }));
  expect(await screen.findByRole("button", { name: /Choose a persona/ })).toBeInTheDocument();
});


it("opens the existing draft review when another tab finishes an interview during setup", async () => {
  sessionStorage.setItem("langan.accessToken", "saved");
  window.location.hash = "#/interview?step=interview";
  const fallback = vi.mocked(fetch).getMockImplementation()!;
  vi.mocked(fetch).mockImplementation(async (url, options) => {
    const path = String(url);
    if (path.endsWith("/api/interviews") && options?.method === "POST") {
      expect(JSON.parse(String(options.body))).toMatchObject({ role: "Director", topics: ["Project handover"] });
      return json({ detail: { message: "You already have an open interview", interview_id: "other" } }, 409);
    }
    if (path.endsWith("/api/interviews/other")) return json({
      user_id: "1", interview_id: "other", confirmed_at: null, status: "completed",
      turns: [{ id: 1, question: "What helped?", answer: "A checklist" }],
    });
    return fallback(url, options);
  });
  const user = userEvent.setup();
  render(<App />);
  await user.selectOptions(await screen.findByLabelText("Role"), "Director");
  await user.click(screen.getByLabelText("Project handover"));
  await user.click(screen.getByRole("button", { name: "Start interview" }));
  await user.click(await screen.findByRole("button", { name: "View transcript" }));
  expect(await screen.findByDisplayValue("A checklist")).toBeInTheDocument();
  expect(window.location.hash).toBe("#/interview?step=review&interview=other");
});

it("returns to the confirmed interview and keeps documents accessible without restarting", async () => {
  sessionStorage.setItem("langan.accessToken", "saved");
  window.location.hash = "#/interview?step=review&interview=first";
  const first = {
    user_id: "1", interview_id: "first", status: "completed", confirmed_at: null as string | null,
    document_id: null as number | null, topics: ["Handover"], turns: [{ id: 1, question: "What helped?", answer: "The field notes" }],
  };
  const fallback = vi.mocked(fetch).getMockImplementation()!;
  vi.mocked(fetch).mockImplementation(async (url, options) => {
    const path = String(url);
    if (path.endsWith("/api/interviews/first/confirm")) {
      first.confirmed_at = "2026-11-16";
      first.document_id = 7;
      return json(first);
    }
    if (path.endsWith("/api/documents/7")) return json({ filename: "first-transcript.md", status: "ready" });
    if (path.endsWith("/api/interviews/first")) return json(first);
    if (path.includes("/api/interviews?status=completed")) return json({ items: [first] });
    if (path.includes("/api/interviews?limit=")) return json({ items: [first] });
    return fallback(url, options);
  });
  const user = userEvent.setup();
  render(<App />);
  await user.click(await screen.findByRole("button", { name: "Confirm transcript" }));
  await screen.findByText("Transcript ready");
  await user.click(screen.getByRole("link", { name: "Chat" }));
  await user.click(screen.getByRole("link", { name: "My Knowledge" }));
  // with it confirmed, My Knowledge sets up a new interview; the confirmed one is still listed
  expect(await screen.findByRole("button", { name: "Begin preparation" })).toBeEnabled();
  await user.selectOptions(screen.getByLabelText("Saved interviews"), "first");
  await user.click(within(screen.getByRole("navigation", { name: "Contribution steps" })).getByRole("button", { name: /Review$/ }));
  // a finished interview opens on its review, not on a step that is locked
  expect(await screen.findByDisplayValue("The field notes")).toHaveAttribute("readonly");
  expect(await screen.findByText(/first-transcript.md/)).toBeVisible();
  expect(window.location.hash).toBe("#/interview?step=review&interview=first");
  const steps = within(screen.getByRole("navigation", { name: "Contribution steps" }));
  expect(steps.getByRole("button", { name: /Interview$/ })).toBeEnabled();
  expect(steps.getByRole("button", { name: /Preparation$/ })).toBeEnabled();
  expect(steps.getByRole("button", { name: /Documents$/ })).toBeEnabled();
  expect(steps.getByRole("button", { name: /Processing$/ })).toBeEnabled();
  await user.click(steps.getByRole("button", { name: /Interview$/ }));
  expect(await screen.findByRole("button", { name: "View transcript" })).toBeEnabled();
  expect(screen.getByRole("button", { name: "Start a new interview" })).toBeEnabled();
});
