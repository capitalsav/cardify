import { describe, expect, it } from "vitest";

import { formatFactValue } from "./format-fact";

describe("formatFactValue", () => {
  it("shows text as it is", () => {
    expect(formatFactValue({ type: "text", text: "Germany" })).toBe("Germany");
  });

  it("joins list items with commas", () => {
    expect(formatFactValue({ type: "list", items: ["Red", "Cream"] })).toBe("Red, Cream");
  });

  it.each([
    [3, null, "3"],
    [0, null, "0"],
    [13, "years", "13 years"],
    [27.5, "cm", "27.5 cm"],
    [80, "%", "80%"],
    [1963, null, "1963"],
    [545000, "people", "545,000 people"],
    [0.0005, "g", "0.0005 g"],
  ])("shows the number %d with unit %s as %j", (number, unit, expected) => {
    expect(formatFactValue({ type: "number", number, unit })).toBe(expected);
  });

  it.each([
    [7, 15, "kg", "7–15 kg"],
    [null, 5, "kg", "up to 5 kg"],
    [18, null, "years", "from 18 years"],
    [0, null, "m", "from 0 m"],
    [null, 0, "°C", "up to 0 °C"],
    [5, 5, "cm", "5 cm"],
    [-10, 5, "°C", "-10 to 5 °C"],
    [1964, 1989, null, "1964–1989"],
  ])("shows the range %s to %s with unit %s as %j", (min, max, unit, expected) => {
    expect(formatFactValue({ type: "range", min, max, unit })).toBe(expected);
  });
});
