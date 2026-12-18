// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { api, type OpenPoint, type Snapshot, type TermsView } from "../api";
import { OpenPoints } from "../pages/OpenPoints";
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
  confirmed: false, missing: [], confirmed_terms: null,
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
