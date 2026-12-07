vi.mock("../auth/AuthContext", () => ({ useAuth: () => ({ user: { user_id: "u1", name: "Jane Doe" } }) }));
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { HomePage } from "../pages/HomePage";

const stepTitles = (region: HTMLElement) =>
  within(region).getAllByRole("listitem").map(step => step.querySelector("strong")?.textContent);

it("asks who you are, then tells how it works for that choice, and can start over", async () => {
  const user = userEvent.setup();
  render(<HomePage />);
  expect(screen.getByRole("region", { name: "Which sounds like you?" })).toBeInTheDocument();
  // no steps until a choice is made
  expect(screen.queryByRole("list")).toBeNull();

  await user.click(screen.getByRole("button", { name: /I'm new here/ }));
  const newcomer = screen.getByRole("region", { name: "Learn from the people who've done it before." });
  expect(stepTitles(newcomer)).toEqual(["Find", "Ask", "Check"]);
  // no toggle once chosen
  expect(screen.queryByRole("button", { name: /I have knowledge to share/ })).toBeNull();
  expect(within(newcomer).getByRole("heading")).toHaveFocus();

  await user.click(screen.getByRole("button", { name: "Start over" }));
  expect(screen.getByRole("region", { name: "Which sounds like you?" })).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: /I have knowledge to share/ }));
  expect(stepTitles(screen.getByRole("region", { name: "Expertise that stays when people move on." }))).toEqual(["Capture", "Review", "Pass it on"]);
});
