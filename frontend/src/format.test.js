import { describe, expect, it } from "vitest";
import { pct, worstMethod } from "./format.js";

describe("format helpers", () => {
  it("formats a decimal as a percentage", () => {
    expect(pct(0.0304)).toBe("3.04%");
    expect(pct(0.5, 0)).toBe("50%");
  });

  it("finds the method with the largest expected shortfall", () => {
    const methods = [
      { method: "A", es: 0.02 },
      { method: "B", es: 0.05 },
      { method: "C", es: 0.03 },
    ];
    expect(worstMethod(methods).method).toBe("B");
  });

  it("returns null for an empty list", () => {
    expect(worstMethod([])).toBeNull();
  });
});

describe("api paths", () => {
  it("encodes portfolio names so tickers with special characters work", async () => {
    const { portfolioPath } = await import("./api.js");
    expect(portfolioPath("gmv")).toBe("/api/portfolios/gmv");
    expect(portfolioPath("BRK/B & co")).toBe("/api/portfolios/BRK%2FB%20%26%20co");
  });
});
