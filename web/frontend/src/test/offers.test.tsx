// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeAll, expect, test, vi } from "vitest";
import { api, type SensitivityView } from "../api";
import { Source, splitAtQuote } from "../components/Source";
import { CounterOffers, whereItHelps } from "../pages/CounterOffers";

beforeAll(() => {
  HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) { this.open = true; };
  HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) { this.open = false; };
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

const exits = Array.from({ length: 51 }, (_, i) => i * 1e6);
const base = exits.map((x) => x / 2);
const view: SensitivityView = {
  holder: "Founder A", exit: 20e6, exits, base,
  rows: [{ name: "Participation capped at 2x", subject: "Counter-offer: x", payout_delta: 500, ownership_delta_pts: 0, payouts: base.map((b, i) => b + (i >= 15 && i <= 26 ? 500 : 0)), decision: null }],
};

test("the slider changes what an offer is worth, and one click lists it or takes it off", async () => {
  vi.spyOn(api, "sensitivity").mockResolvedValueOnce(view).mockResolvedValue({ ...view, rows: [{ ...view.rows[0], decision: { kind: "whatif", subject: "Counter-offer: x", choice: "propose", at: "" } }] });
  const decide = vi.spyOn(api, "decideWhatIf").mockResolvedValue({} as never);
  render(<CounterOffers onDecided={async () => {}} />);
  expect(await screen.findByText("+€500", { selector: "strong" })).toBeTruthy();
  fireEvent.change(screen.getByRole("slider"), { target: { value: "10" } });
  expect(screen.getByText("€0", { selector: "strong" })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: /add to my list/ }));
  fireEvent.click(await screen.findByRole("button", { name: /on your list, remove it/ }));
  await waitFor(() => expect(decide.mock.calls.map((c) => c[0].choice)).toEqual(["propose", "drop"]));
});

test("the chart is also said in words", () => {
  expect(whereItHelps([0, 1e6, 2e6, 3e6], [0, 5, 5, 0])).toBe("Pays you more from €1M to €2M.");
  expect(whereItHelps([0, 1e6, 2e6, 3e6], [0, 5, 0, 5])).toBe("Pays you more around €1M, and from €3M up.");
  expect(whereItHelps([0, 1e6], [0, 0])).toMatch(/nothing extra/);
});

test("a quote is marked across line breaks, and document text is never treated as HTML or a pattern", async () => {
  expect(splitAtQuote("a 1x (non-\ncumulative) b", "1x (non- cumulative)")).toEqual(["a ", "1x (non-\ncumulative)", " b"]);
  expect(splitAtQuote("abc", "a.c")).toBeNull();
  vi.spyOn(api, "page").mockResolvedValue({ filename: "t.pdf", page: 1, pages: 3, text: "<img src=x> The cap\nis 3x." });
  const { container } = render(<Source doc="term" page={1} quote="The cap is 3x." />);
  fireEvent.click(screen.getByRole("button", { name: "See this quote in the term sheet, page 1" }));
  await waitFor(() => expect(container.querySelector("mark")?.textContent).toBe("The cap\nis 3x."));
  expect(container.querySelector("pre img")).toBeNull();
});
