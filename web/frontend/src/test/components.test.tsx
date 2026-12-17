// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ApiError } from "../api";
import { afterEach, expect, test, vi } from "vitest";
import { DecisionForm } from "../components/DecisionForm";
import { formatEur } from "../components/Money";
import { UploadDrop } from "../components/UploadDrop";

afterEach(cleanup);

const choices = [{ value: "model_right", label: "Model is right" }, { value: "deck_right", label: "Deck is right" }];

test("decision needs a choice and a written reason", async () => {
  const onSubmit = vi.fn(async () => undefined);
  render(<DecisionForm question="Which ARR?" choices={choices} onSubmit={onSubmit} />);
  fireEvent.click(screen.getByText("Record decision"));
  expect(onSubmit).not.toHaveBeenCalled();
  expect(screen.getByText("Pick one option.")).toBeTruthy();
  fireEvent.click(screen.getByLabelText("Model is right"));
  fireEvent.change(screen.getByLabelText(/Why\?/), { target: { value: "too short" } });
  fireEvent.click(screen.getByText("Record decision"));
  expect(onSubmit).not.toHaveBeenCalled();
  expect(screen.getByText(/at least 10 characters/)).toBeTruthy();
  fireEvent.change(screen.getByLabelText(/Why\?/), { target: { value: "The model is audited monthly." } });
  fireEvent.click(screen.getByText("Record decision"));
  await waitFor(() => expect(onSubmit).toHaveBeenCalledWith({ choice: "model_right", reason: "The model is audited monthly.", cell: undefined }));
});

test("deck-is-right also needs the model cell; server refusal is shown", async () => {
  const onSubmit = vi.fn(async () => { throw new ApiError("validation", "You used this reason before.", "Write a reason for this item.", 422); });
  render(<DecisionForm question="Which?" choices={choices} cellChoice="deck_right" onSubmit={onSubmit} />);
  fireEvent.click(screen.getByLabelText("Deck is right"));
  fireEvent.change(screen.getByLabelText(/Why\?/), { target: { value: "Burn changed last quarter." } });
  fireEvent.click(screen.getByText("Record decision"));
  expect(onSubmit).not.toHaveBeenCalled();
  fireEvent.change(screen.getByLabelText(/model cell/), { target: { value: "Summary!B3" } });
  fireEvent.click(screen.getByText("Record decision"));
  expect(await screen.findByText(/You used this reason before/)).toBeTruthy();
  expect(onSubmit).toHaveBeenCalledWith({ choice: "deck_right", reason: "Burn changed last quarter.", cell: "Summary!B3" });
});

test("upload rejects wrong type and files over 20 MB", () => {
  const onFiles = vi.fn();
  const { container } = render(<UploadDrop onFiles={onFiles} />);
  const input = container.querySelector("input[type=file]")!;
  fireEvent.change(input, { target: { files: [new File(["x"], "notes.txt")] } });
  expect(screen.getByRole("alert").textContent).toMatch(/not a PDF/);
  const big = new File(["x"], "deck.pdf");
  Object.defineProperty(big, "size", { value: 21 * 1024 * 1024 });
  fireEvent.change(input, { target: { files: [big] } });
  expect(screen.getByRole("alert").textContent).toMatch(/20 MB/);
  fireEvent.change(input, { target: { files: [new File(["x"], "term_sheet.PDF")] } });
  expect(onFiles).toHaveBeenCalledTimes(1);
});

test("euros format with no decimals", () => {
  expect(formatEur(6677419)).toBe("€6,677,419");
});
