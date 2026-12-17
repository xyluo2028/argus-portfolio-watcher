import { expect, test } from "@playwright/test";
import type { AlertRule } from "../src/api";
import { byProximity, splitActive } from "../src/pages/Alerts";

const rule = (id: number, active: boolean, distance?: number): AlertRule => ({
  id, symbol: "TEST", kind: "price_below", threshold: 1, unit: "$", label: `rule ${id}`, note: null, active, created_by: "ui",
  now: active && distance != null ? { distance_pct: distance } : null,
});

test("active rules come first, nearest to their level first; turned-off rules go in their own group (B-252)", () => {
  const alerts = [rule(1, false), rule(2, true, 9), rule(3, false), rule(4, true, -1.5), rule(5, true)];
  const sorted = splitActive(byProximity(alerts));
  expect(sorted.active.map((a) => a.id)).toEqual([4, 2, 5]);
  expect(sorted.off.map((a) => a.id)).toEqual([1, 3]);
  // Sorted by symbol instead: still split, each group keeps the given order.
  const asGiven = splitActive(alerts);
  expect(asGiven.active.map((a) => a.id)).toEqual([2, 4, 5]);
  expect(asGiven.off.map((a) => a.id)).toEqual([1, 3]);
});
