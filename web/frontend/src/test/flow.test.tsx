// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { api, type OpenPoint, type Snapshot, type TermsView } from "../api";
import { Dialog } from "../components/Dialog";
import { HowItWorks } from "../components/HowItWorks";
import { OpenPoints } from "../pages/OpenPoints";
import { RevealPage } from "../pages/RevealPage";
import { TermsPage } from "../pages/TermsPage";

afterEach(() => { cleanup(); vi.restoreAllMocks(); });

const clause = {
  kind: "clause", subject: "Liquidation preference", impact_20m: 600000, status: "undecided",
  choices: [
    { value: "negotiate", label: "Negotiate", reason_required: false, cell_required: false },
    { value: "accept", label: "Accept", reason_required: true, cell_required: false },
  ],
  clause: { found_quote: "1x participating", page: 1, standard: "1x non-participating", what_changes: "", cost: "", glossary: "", standard_source: "", decision: null },
} as unknown as OpenPoint;

test("an open point saves in one click, and asks for a reason only to accept", async () => {
  const post = vi.spyOn(api, "decideClause").mockResolvedValue({} as never);
  const saved = vi.fn(async () => {});
  render(<OpenPoints points={[clause]} onSaved={saved} />);
  expect(screen.getByText("Not decided yet")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Negotiate" }));
  await waitFor(() => expect(saved).toHaveBeenCalledOnce());
  expect(post).toHaveBeenLastCalledWith({ subject: clause.subject, choice: "negotiate", reason: "" });

  fireEvent.click(screen.getByRole("button", { name: /Accept/ }));
  fireEvent.click(screen.getByRole("button", { name: "Save" }));
  expect(post).toHaveBeenCalledOnce();
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "Our lead will not move on this" } });
  fireEvent.click(screen.getByRole("button", { name: "Save" }));
  await waitFor(() => expect(post).toHaveBeenLastCalledWith({ subject: clause.subject, choice: "accept", reason: "Our lead will not move on this" }));
});

const term = (key: string, o: object) => ({ key, label: key, input: "money", options: null, value: 1, status: "found", quote: key, page: 1, source_label: "patterns", safe_only: false, document_tick_ok: true, moves_numbers: true, ...o });
const view = {
  status: "ready",
  confirmed: false, missing: [], other_currency: [], confirmed_terms: null,
  documents: [{ doc: "term", filename: "term_sheet.pdf", groups: [{ name: "Price", terms: [
    term("amount", {}), term("anti_dilution", { document_tick_ok: false }), term("pro_rata", { document_tick_ok: false, moves_numbers: false }),
  ] }] }],
} as unknown as TermsView;

test("terms go on by themselves after the last required check, and only then", async () => {
  vi.spyOn(api, "terms").mockResolvedValue(view);
  const post = vi.spyOn(api, "confirmTerms").mockResolvedValue({} as never);
  const go = vi.fn();
  render(<TermsPage snap={{ settings: { mode: "no_llm" } } as Snapshot} refresh={async () => {}} go={go} />);
  fireEvent.click(await screen.findByRole("checkbox", { name: /this value with its quote/ }));
  expect(post).not.toHaveBeenCalled();
  expect(screen.getByText("not checked by you")).toBeTruthy(); // the uncertain term that moves no number does not block
  fireEvent.click(screen.getByRole("button", { name: /^Confirm/ }));
  await waitFor(() => expect(go).toHaveBeenCalledWith(3));
  expect(post.mock.calls[0][0].documents.term).toMatchObject({ document_tick: true, own_ticks: ["anti_dilution"] });
});

test("while AI reads, the terms page polls, offers a way out, and then shows the terms", async () => {
  const reading = { status: "reading", what: ["term sheet", "existing SAFE"], elapsed_seconds: 3, can_skip: false, limit_seconds: 45 } as const;
  const get = vi.spyOn(api, "terms").mockResolvedValueOnce({ ...reading, what: [...reading.what] }).mockResolvedValueOnce({ ...reading, what: ["term sheet"], elapsed_seconds: 11, can_skip: true }).mockResolvedValue(view);
  const skip = vi.spyOn(api, "readWithoutAi").mockResolvedValue(undefined);
  const refresh = vi.fn(async () => {});
  render(<TermsPage snap={{ settings: { mode: "hosted" } } as Snapshot} refresh={refresh} go={vi.fn()} />);
  expect(await screen.findByText("AI is reading your term sheet and your existing SAFE.")).toBeTruthy();
  expect(screen.queryByRole("button", { name: /read without AI/ })).toBeNull();
  fireEvent.click(await screen.findByRole("button", { name: "Don't wait, go on without AI" }, { timeout: 2500 })); // the second answer came by itself
  await waitFor(() => expect(skip).toHaveBeenCalledWith("terms"));
  expect(await screen.findByRole("checkbox", { name: /this value with its quote/ })).toBeTruthy();
  expect(get).toHaveBeenCalledTimes(3);
  expect(refresh).toHaveBeenCalledOnce();
});

test("How it works opens with the video first, and keeps the steps when the file is missing", () => {
  HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) { this.open = true; }; // jsdom has no modal dialogs
  HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) { this.open = false; };
  const dialog = (open: boolean) => <Dialog open={open} title="How it works" onClose={() => {}}><HowItWorks step={0} /></Dialog>;
  const { container, rerender } = render(dialog(false));
  expect(container.querySelector("video")).toBeNull();
  rerender(dialog(true));
  const video = container.querySelector("video")!;
  expect(video.preload).toBe("none");
  expect(video.querySelector("track")!.default).toBe(false);
  expect(video.nextElementSibling!.className).toBe("guide");
  fireEvent.error(video);
  expect(container.querySelector("video")).toBeNull();
  expect(container.querySelectorAll(".guide li")).toHaveLength(5);
});

test("the report button waits until the server has unlocked the report", async () => {
  // on a slow connection a click before that was silently thrown back to the reveal
  vi.spyOn(api, "reveal").mockResolvedValue({ holder: "Founder A", far_count: 0, gaps: [], ownership: [], waterfall: { exits: [], rows: [] }, runway: { cells: [], missing: [], other_currency: [], choices: [], months: 12, cash: 1, monthly_burn: 1, amount: 1, new_money_months: 1 }, price_per_share: 1, new_pool_shares: 0, notes: [], assumptions: [], modelling_choices: "", glossary: {} } as never);
  let unlock = () => {};
  render(<RevealPage snap={{} as Snapshot} refresh={() => new Promise<void>((r) => { unlock = r; })} go={vi.fn()} />);
  await waitFor(() => expect(api.reveal).toHaveBeenCalled());
  await new Promise((r) => setTimeout(r, 30));
  expect(screen.queryByRole("button", { name: "See my report" })).toBeNull();
  unlock();
  expect(await screen.findByRole("button", { name: "See my report" })).toBeTruthy();
});

test("when the model has several cash values, one click picks the cell and the runway appears", async () => {
  const view = (chosen_cell: string | null) => ({
    holder: "Founder A", far_count: 0, ownership: [], waterfall: { exits: [], rows: [] }, price_per_share: 1, new_pool_shares: 0, notes: [], assumptions: [], modelling_choices: "", glossary: {}, example_note: null,
    gaps: [{ metric: "runway_months", unit: "months", guess: 12, maths: chosen_cell ? 31 : null, main_driver: null, parts: [] }],
    runway: { cells: [], missing: [], other_currency: [], months: chosen_cell ? 31 : null, cash: 1100000, monthly_burn: 100000, amount: 2000000, new_money_months: 20, choices: [{ metric: "cash", chosen_cell, candidates: [
      { value: 1100000, cell: "Summary!B2", label: "Cash", column: "Jan", sheet: "Summary", currency: "EUR" },
      { value: 900000, cell: "Summary!D2", label: "Cash", column: "Mar", sheet: "Summary", currency: "unknown" },
    ] }] },
  }) as never;
  const post = vi.spyOn(api, "reveal").mockResolvedValueOnce(view(null)).mockResolvedValue(view("Summary!B2"));
  render(<RevealPage snap={{} as Snapshot} refresh={async () => {}} go={vi.fn()} />);
  expect(await screen.findByText("Not calculated yet")).toBeTruthy();
  expect(screen.getByRole("button", { name: "See my report" })).toBeTruthy(); // nothing else is blocked
  expect(screen.getByRole("button", { name: "900,000, Mar, Summary!D2" })).toBeTruthy();
  expect(screen.getByLabelText("Another amount for cash")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "€1,100,000, Jan, Summary!B2" }));
  await waitFor(() => expect(post).toHaveBeenLastCalledWith({ cash: null, monthly_burn: null, cash_cell: "Summary!B2" }));
  expect(await screen.findByText("31 months", { selector: ".result-value" })).toBeTruthy();
  expect(screen.getByRole("button", { name: /Summary!B2/ }).getAttribute("aria-pressed")).toBe("true");
});
