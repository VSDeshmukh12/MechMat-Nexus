import { describe, expect, it } from "vitest";
import { fixed, fmt, pct, r2Reading, shortFamily } from "./format";
describe("format", () => {
  it("never renders missing values as 0", () => { expect(fmt(null)).toBe("—"); expect(fmt(undefined)).toBe("—"); expect(fmt(NaN)).toBe("—"); expect(fixed(null)).toBe("n/a"); expect(pct(null)).toBe("—"); });
  it("keeps a genuine zero", () => expect(fmt(0)).toBe("0"));
  it("scales digits with magnitude", () => { expect(fmt(2700)).toBe("2,700"); expect(fmt(462.06)).toBe("462.1"); expect(fmt(0.3333)).toBe("0.333"); });
  it("labels reliability honestly", () => { expect(r2Reading(-0.2).tone).toBe("bad"); expect(r2Reading(0.5).tone).toBe("warn"); expect(r2Reading(0.95).tone).toBe("good"); expect(r2Reading(null).text).toBe("no result"); });
  it("shortens family names", () => expect(shortFamily("Copper-base / other non-ferrous")).toBe("Copper alloy"));
});
