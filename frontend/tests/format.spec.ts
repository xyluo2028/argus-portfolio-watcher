import { expect, test } from "@playwright/test";
import { typeMix } from "../src/format";

const text = (rows: { key: string; weight_pct: number }[]) => typeMix(rows).map((t) => `${t.label} ${t.pct}`).join(" · ");

test("the type mix labels each weight with its own type, largest first", () => {
  expect(text([{ key: "ETF", weight_pct: 51.8 }, { key: "Stock", weight_pct: 48.2 }])).toBe("ETFs 52% · Stocks 48%");
  expect(text([{ key: "Stock", weight_pct: 70 }, { key: "ETF", weight_pct: 30 }])).toBe("Stocks 70% · ETFs 30%");
});

test("a one-type portfolio still shows both types, and other types keep their own label", () => {
  expect(text([{ key: "Stock", weight_pct: 100 }])).toBe("Stocks 100% · ETFs 0%");
  expect(text([{ key: "ETF", weight_pct: 100 }])).toBe("ETFs 100% · Stocks 0%");
  expect(text([{ key: "Stock", weight_pct: 60 }, { key: "Fund", weight_pct: 25 }, { key: "ETF", weight_pct: 15 }]))
    .toBe("Stocks 60% · Fund 25% · ETFs 15%");
});
