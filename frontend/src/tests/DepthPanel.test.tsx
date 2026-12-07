import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { DepthPanel } from "../components/analytics/DepthPanel";

const idle = { isLoading: false, error: null };
const none = { conversations: 0, single_turn: 0, multi_turn: 0, avg_questions: null, short: 0, medium: 0, long: 0 };

describe("DepthPanel", () => {
  it("shows questions per chat, the follow-up share and chats by time in chat", () => {
    render(<DepthPanel depth={{ conversations: 1200, single_turn: 400, multi_turn: 800, avg_questions: 2.456, short: 300, medium: 700, long: 200 }} {...idle}/>);
    expect(screen.getByRole("heading", { name: "Conversation Depth" })).toBeInTheDocument();
    expect(screen.getByText("2.5")).toBeInTheDocument();
    expect(screen.getByText("67%")).toBeInTheDocument();
    expect(screen.getByText("800 of 1,200 had more than one question")).toBeInTheDocument();
    const buckets = within(screen.getByRole("list", { name: "Chats by estimated time in chat" })).getAllByRole("listitem");
    expect(buckets.map(b => b.textContent)).toEqual(["Under 1 Minute300", "1 to 10 Minutes700", "Over 10 Minutes200"]);
  });
  it("says why it's empty: loading, failed or no chats", () => {
    const { rerender } = render(<DepthPanel depth={none} {...idle}/>);
    expect(screen.getByText("No conversations in this period.")).toBeInTheDocument();
    rerender(<DepthPanel depth={undefined} isLoading error={null}/>);
    expect(screen.getByText("Loading conversation depth…")).toBeInTheDocument();
    rerender(<DepthPanel depth={undefined} isLoading={false} error="boom"/>);
    expect(screen.getByText("Conversation depth could not be loaded.")).toBeInTheDocument();
  });
});
