import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ANALYTICS_ICON_NAMES, AnalyticsIcon } from "../components/analytics/AnalyticsIcons";
import { HighlightsPanel } from "../components/analytics/HighlightsPanel";
import { Empty } from "../components/analytics/panelShared";

describe("AnalyticsIcon", () => {
  it("draws every icon as a hidden, unfocusable line icon", () => {
    expect(ANALYTICS_ICON_NAMES).toHaveLength(17);
    for (const name of ANALYTICS_ICON_NAMES) {
      const { container, unmount } = render(<AnalyticsIcon name={name}/>);
      const svg = container.querySelector("svg")!;
      expect(svg).toHaveAttribute("data-icon", name);
      expect(svg).toHaveAttribute("aria-hidden", "true");
      expect(svg).toHaveAttribute("focusable", "false");
      expect(svg).toHaveAttribute("viewBox", "0 0 24 24");
      expect(svg).toHaveAttribute("stroke", "currentColor");
      expect(svg.children.length).toBeGreaterThan(0);
      unmount();
    }
  });
  it("takes a size", () => {
    const { container } = render(<AnalyticsIcon name="time" size={22}/>);
    expect(container.querySelector("svg")).toHaveAttribute("width", "22");
  });
});

describe("Empty", () => {
  it("keeps the message as text and hides the badge from screen readers", () => {
    const { container } = render(<Empty icon="review" text="No personas in review yet."/>);
    expect(screen.getByText("No personas in review yet.").tagName).toBe("P");
    const badge = container.querySelector(".analytics-empty-badge")!;
    expect(badge).toHaveAttribute("aria-hidden", "true");
    expect(badge.querySelector('svg[data-icon="review"]')).not.toBeNull();
  });
  it("leaves the panel heading's name alone", () => {
    render(<HighlightsPanel isLoading={false} error={null}/>);
    expect(screen.getByRole("region", { name: "Highlights" })).toBeInTheDocument();
    expect(screen.getByText("Not enough activity this period for highlights.")).toBeInTheDocument();
  });
});
