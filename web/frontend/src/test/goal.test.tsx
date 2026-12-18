// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { api, type GoalView, type WhatIfPlan, type WhatIfState } from "../api";
import { SignCard } from "../pages/SignCard";
import { WhatIfPanel } from "../pages/WhatIfPanel";

afterEach(() => { cleanup(); vi.restoreAllMocks(); });

const goal: GoalView = { text: "Founder A takes home at least €7,300,000", metric: "payout", target: 7.3e6, exit: 20e6, exit_assumed: true, keep: ["Pre-money valuation"], search: null };
const plan: WhatIfPlan = { plan_id: 1, source: "llm", source_label: "AI model", scenarios: [], problems: [], placeholder: "", goal };
const found: WhatIfState = {
  reading: null,
  plan: { ...plan, goal: { ...goal, search: {
    found_by: "agent", start: 6.6e6, already: false, reached: true, best: null, values: [7.4e6], runway: [26], runway_now: 31,
    steps: [{ why: "Participation costs most.", tries: [{ changes: ["Pre-money valuation"], value: null, reached: false, refused: "must not change" }, { changes: ["Amount raised: EUR 1,500,000"], value: 7.4e6, reached: true, refused: "" }] }],
  } } },
  results: { holder: "Founder A", base_ownership: 0.3, exits: [20e6], rows: [{ name: "x", changes: ["Amount raised: EUR 1,500,000"], ownership_delta_pts: 0, payout_deltas: [{ exit: 20e6, delta: 8e5 }], effect: "" }] },
};

test("a goal is confirmed before the agent searches, then every step and the runway it costs are shown", async () => {
  vi.spyOn(api, "whatif").mockResolvedValueOnce({ plan: null, results: null, reading: null }).mockResolvedValueOnce({ plan, results: null, reading: null }).mockResolvedValue(found);
  vi.spyOn(api, "plan").mockResolvedValue(plan);
  const run = vi.spyOn(api, "run").mockResolvedValue({} as never);
  render(<WhatIfPanel onDecided={async () => {}} />);
  fireEvent.click(await screen.findByRole("button", { name: "Example goal" }));
  fireEvent.click(screen.getByRole("button", { name: "Ask" }));
  expect(await screen.findByText(/Will not be changed: Pre-money valuation/)).toBeTruthy();
  expect(screen.getByText(/You gave no sale price/)).toBeTruthy();
  expect(run).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Yes, find a way" }));
  expect(await screen.findByText("One way to reach your goal")).toBeTruthy();
  expect(screen.getByText(/lasts 26 months, not 31/)).toBeTruthy();
  expect(screen.getByText(/refused by our checks, must not change/)).toBeTruthy();
});

test("the second answer is compared with the first one, without a verdict", async () => {
  const sign = vi.spyOn(api, "sign").mockResolvedValue({ answer: "no", at: "" }), saved = vi.fn(async () => {});
  const { rerender } = render(<SignCard before="yes" onSaved={saved} />);
  fireEvent.click(screen.getByRole("button", { name: "No" }));
  await waitFor(() => expect(saved).toHaveBeenCalled());
  expect(sign).toHaveBeenCalledWith("no");
  rerender(<SignCard before="yes" after="no" onSaved={saved} />);
  expect(screen.getByRole("status").textContent).toMatch(/changed your answer, from yes to no/);
});
