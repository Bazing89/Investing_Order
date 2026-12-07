import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RangePicker, presetRange, rangeDates, rangeProblem, spanDays } from "../components/analytics/RangePicker";

describe("RangePicker", () => {
  // only Date is faked, so user-event's timers still run
  beforeEach(() => { vi.useFakeTimers({ toFake: ["Date"] }); vi.setSystemTime(new Date("2026-11-15T12:00:00Z")); });
  afterEach(() => { vi.useRealTimers(); });

  it("names the select and sends presets straight away", async () => {
    const onChange = vi.fn();
    const user = userEvent.setup(); render(<RangePicker onChange={onChange}/>);
    const select = screen.getByRole("combobox", { name: "Date Range" });
    expect(select).toHaveValue("30");
    await user.selectOptions(select, "7");
    expect(onChange).toHaveBeenLastCalledWith({ days: 7 });
    expect(screen.queryByRole("group", { name: "Custom Dates" })).not.toBeInTheDocument();
  });
  it("starts custom dates from the shown range and only sends usable ones", async () => {
    const onChange = vi.fn();
    const user = userEvent.setup(); render(<RangePicker shown={{ from: "2026-10-04", to: "2026-11-02" }} onChange={onChange}/>);
    await user.selectOptions(screen.getByLabelText("Date Range"), "custom");
    expect(screen.getByRole("group", { name: "Custom Dates" })).toBeInTheDocument();
    const from = screen.getByLabelText("From"), to = screen.getByLabelText("To");
    expect(from).toHaveValue("2026-10-04");
    expect(to).toHaveValue("2026-11-02");
    expect(onChange).not.toHaveBeenCalled();

    // a missing date flags just that field
    fireEvent.change(from, { target: { value: "" } });
    expect(screen.getByRole("alert")).toHaveTextContent("Pick both dates.");
    expect(from).toHaveAttribute("aria-invalid", "true");
    expect(to).not.toHaveAttribute("aria-invalid");
    expect(from).toHaveAccessibleDescription("Pick both dates.");

    // a backwards pair flags both
    fireEvent.change(from, { target: { value: "2026-11-10" } });
    expect(screen.getByRole("alert")).toHaveTextContent("The start date has to be on or before the end date.");
    expect(to).toHaveAttribute("aria-invalid", "true");
    expect(onChange).not.toHaveBeenCalled();

    fireEvent.change(from, { target: { value: "2026-10-20" } });
    expect(onChange).toHaveBeenLastCalledWith({ start: "2026-10-20", end: "2026-11-02" });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(from).not.toHaveAttribute("aria-invalid");
    expect(from).not.toHaveAttribute("aria-describedby");
  });
});

describe("presetRange", () => {
  it("sends days for rolling presets and dates for calendar months, in UTC", () => {
    // late on the 15th in UTC, which is already the 16th east of it
    const now = new Date("2026-03-15T23:30:00Z");
    expect(presetRange("1", now)).toEqual({ days: 1 });
    expect(presetRange("365", now)).toEqual({ days: 365 });
    expect(presetRange("month", now)).toEqual({ start: "2026-03-01", end: "2026-03-15" });
    expect(presetRange("last-month", now)).toEqual({ start: "2026-02-01", end: "2026-02-28" });
    expect(presetRange("last-month", new Date("2026-01-10T00:00:00Z"))).toEqual({ start: "2025-12-01", end: "2025-12-31" });
  });
});

describe("rangeProblem", () => {
  const today = "2026-03-15";
  it("accepts a usable range and says what is wrong with the rest", () => {
    expect(rangeProblem("2026-03-01", today, today)).toBeNull();
    expect(rangeProblem("", today, today)).toBe("Pick both dates.");
    expect(rangeProblem("2026-03-10", "2026-03-16", today)).toBe("Dates can't be in the future.");
    expect(rangeProblem("2026-03-10", "2026-03-01", today)).toBe("The start date has to be on or before the end date.");
    // 366 days is one too many, 365 is fine
    expect(rangeProblem("2025-03-15", today, today)).toBe("Pick at most 365 days.");
    expect(rangeProblem("2025-03-16", today, today)).toBeNull();
  });
  it("counts both ends", () => {
    expect(spanDays(today, today)).toBe(1);
    expect(spanDays("2026-02-01", "2026-02-28")).toBe(28);
  });
});

describe("rangeDates", () => {
  it("gives the days a range covers, so custom dates start from what was just picked", () => {
    const now = new Date("2026-11-30T09:00:00Z");
    expect(rangeDates({ days: 7 }, now)).toEqual({ from: "2026-11-24", to: "2026-11-30" });
    expect(rangeDates({ days: 1 }, now)).toEqual({ from: "2026-11-30", to: "2026-11-30" });
    expect(rangeDates({ start: "2026-10-01", end: "2026-10-31" }, now)).toEqual({ from: "2026-10-01", to: "2026-10-31" });
  });
  it("won't take a start before 2000, which the backend refuses", () => {
    expect(rangeProblem("1999-12-31", "2000-01-05", "2026-11-30")).toBe("Pick a start date from 2000 on.");
    expect(rangeProblem("2000-01-01", "2000-01-05", "2026-11-30")).toBeNull();
  });
});
