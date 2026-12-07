import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactElement } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../auth/AuthContext";
import { LoginScreen } from "../pages/LoginScreen";
import { RegistrationScreen } from "../pages/RegistrationScreen";

const USER = {
  user_id: "1",
  email: "jamie@example.com",
  name: "Jamie Example",
  role: "user",
  date_created: "2026-01-01T00:00:00Z",
};

const json = (body: unknown, status = 200) =>
  Promise.resolve(new Response(JSON.stringify(body), { status }));

function mockFetch(handler: (url: string, init?: RequestInit) => Promise<Response>) {
  const fn = vi.fn((url: string, init?: RequestInit) => handler(url, init));
  vi.stubGlobal("fetch", fn);
  return fn;
}

const renderWithAuth = (ui: ReactElement) => render(<AuthProvider>{ui}</AuthProvider>);

afterEach(() => vi.unstubAllGlobals());

describe("LoginScreen", () => {
  it("validates required fields before calling the API", async () => {
    const fetchMock = mockFetch(() => json({}));
    const user = userEvent.setup();
    renderWithAuth(<LoginScreen />);

    await user.click(screen.getByRole("button", { name: "Log in" }));
    expect(screen.getByText("Enter your email address.")).toBeInTheDocument();
    expect(screen.getByText("Enter your password.")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("shows the backend message for incorrect credentials and prevents double submits", async () => {
    let resolve!: (r: Response) => void;
    const fetchMock = mockFetch(
      () => new Promise<Response>((r) => (resolve = r)),
    );
    const user = userEvent.setup();
    renderWithAuth(<LoginScreen />);

    await user.type(screen.getByLabelText("Email"), "jamie@example.com");
    await user.type(screen.getByLabelText("Password"), "wrong-password");
    await user.click(screen.getByRole("button", { name: "Log in" }));

    const busy = await screen.findByRole("button", { name: "Logging in…" });
    expect(busy).toBeDisabled();
    await user.click(busy);
    expect(fetchMock).toHaveBeenCalledTimes(1);

    resolve(new Response(JSON.stringify({ detail: "Incorrect email or password" }), { status: 401 }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect email or password");
    expect(screen.getByRole("button", { name: "Log in" })).toBeEnabled();
  });

  it("reports an unavailable backend", async () => {
    mockFetch(() => Promise.reject(new TypeError("Failed to fetch")));
    const user = userEvent.setup();
    renderWithAuth(<LoginScreen />);

    await user.type(screen.getByLabelText("Email"), "jamie@example.com");
    await user.type(screen.getByLabelText("Password"), "whatever1");
    await user.click(screen.getByRole("button", { name: "Log in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Cannot reach the server");
  });
});

async function fillRegistration(user: ReturnType<typeof userEvent.setup>, password = "long-enough-1") {
  await user.type(screen.getByLabelText("Full name"), "Jamie Example");
  await user.type(screen.getByLabelText("Email"), "jamie@example.com");
  await user.type(screen.getByLabelText("Password"), password);
  await user.type(screen.getByLabelText("Confirm password"), password);
}

describe("RegistrationScreen", () => {
  it("validates email, password length, and matching passwords without calling the API", async () => {
    const fetchMock = mockFetch(() => json({}));
    const user = userEvent.setup();
    render(<RegistrationScreen />);

    await user.type(screen.getByLabelText("Full name"), "Jamie Example");
    await user.type(screen.getByLabelText("Email"), "invalid");
    await user.type(screen.getByLabelText("Password"), "short");
    await user.type(screen.getByLabelText("Confirm password"), "different");
    await user.click(screen.getByRole("button", { name: "Create account" }));

    expect(screen.getByText("Enter a valid email address.")).toBeInTheDocument();
    expect(screen.getByText("Password must be at least 8 characters.")).toBeInTheDocument();
    expect(screen.getByText("Passwords do not match.")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("submits name/email/password only and reports success once", async () => {
    const fetchMock = mockFetch(() => json(USER, 201));
    const onRegistered = vi.fn();
    const user = userEvent.setup();
    render(<RegistrationScreen onRegistered={onRegistered} />);

    await fillRegistration(user);
    await user.click(screen.getByRole("button", { name: "Create account" }));

    await waitFor(() => expect(onRegistered).toHaveBeenCalledOnce());
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toMatch(/\/api\/auth\/register$/);
    expect(JSON.parse(init!.body as string)).toEqual({
      email: "jamie@example.com",
      password: "long-enough-1",
      name: "Jamie Example",
    });
  });

  it.each([
    ["duplicate email", () => json({ detail: "Email already registered" }, 409), "Email already registered"],
    ["validation error", () => json({ detail: [{ loc: ["body", "password"], msg: "String should have at least 8 characters" }] }, 422), "String should have at least 8 characters"],
    ["network failure", () => Promise.reject(new TypeError("Failed to fetch")), "Cannot reach the server"],
  ])("reports %s without completing registration", async (_case, response, message) => {
    mockFetch(response);
    const user = userEvent.setup();
    const onRegistered = vi.fn();
    render(<RegistrationScreen onRegistered={onRegistered} />);

    await fillRegistration(user);
    await user.click(screen.getByRole("button", { name: "Create account" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(message);
    expect(onRegistered).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Create account" })).toBeEnabled();
  });
});
