// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "../App";
import { api, ApiError, session, type Snapshot } from "../api";

const snap = (o: Partial<Snapshot> = {}) => ({
  session_id: "s1", unlocked_step: 0, blocked_reason: null, steps: [], files: null, notices: [], disclaimer: "",
  settings: { mode: "no_llm", ollama_available: false, keys_present: { groq: false, gemini: false, openrouter: false }, hosted_providers: [], reading_mode: "" },
  ai_usage: { calls: 0, tokens: 0, providers: ["none"], cost_eur: 0 }, ...o,
}) as Snapshot;
const loaded = snap({ unlocked_step: 1, files: { source: "your files", files: { term: "t.pdf" }, term_pages: 1, safe_pages: 0, model_metrics: 1, deck_pages: 0, cap_holders: 1 } });

beforeEach(() => {
  HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) { this.open = true; }; // jsdom has no modal dialogs
  HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) { this.open = false; };
  HTMLElement.prototype.hidePopover ??= () => {};
  window.scrollTo = () => {};
  location.hash = "";
});
afterEach(() => { cleanup(); vi.restoreAllMocks(); sessionStorage.clear(); });

test("a saved file opens at the furthest unlocked step, and a refused one says why", async () => {
  vi.spyOn(api, "createSession").mockResolvedValue(snap());
  vi.spyOn(api, "snapshot").mockResolvedValue(loaded);
  vi.spyOn(api, "guesses").mockReturnValue(new Promise(() => {}));
  const post = vi.spyOn(api, "resume").mockRejectedValueOnce(new ApiError("bad_file", "This saved file cannot be used.", "Choose another.", 400)).mockResolvedValue(loaded);
  render(<App />);
  expect(await screen.findByRole("button", { name: "Try the sample company" })).toBeTruthy();
  expect(screen.queryByText("Save and finish later", { selector: "button" })).toBeNull(); // nothing to save yet
  const file = new File(["{}"], "round-check-saved.json");
  const pick = () => fireEvent.change(screen.getByLabelText(/The file you got from/), { target: { files: [file] } });
  pick();
  expect((await screen.findByRole("alert")).textContent).toContain("This saved file cannot be used.");
  pick();
  await waitFor(() => expect(location.hash).toBe("#/step/2"));
  expect(post).toHaveBeenLastCalledWith(file);
});

test("the menu offers the file once documents are loaded, and says to keep it private", async () => {
  session.set("s1");
  vi.spyOn(api, "snapshot").mockResolvedValue(loaded);
  render(<App />);
  fireEvent.click(await screen.findByText("Save and finish later", { selector: "button" }));
  expect(screen.getByText(/contains the text of your documents, so keep it private/)).toBeTruthy();
  expect(screen.getByText("Download my saved file").getAttribute("href")).toBe("/api/sessions/s1/save");
});

test("an expired session points to the saved file; a first visit does not", async () => {
  session.set("old");
  vi.spyOn(api, "snapshot").mockRejectedValue(new ApiError("session_not_found", "This session has expired or does not exist.", "If you saved a file, continue from it.", 404));
  vi.spyOn(api, "createSession").mockResolvedValue(snap());
  render(<App />);
  expect(await screen.findByText(/has expired.*If you saved a file/)).toBeTruthy();
  cleanup(); sessionStorage.clear();
  render(<App />);
  expect(await screen.findByRole("button", { name: "Try the sample company" })).toBeTruthy();
  expect(screen.queryByText(/has expired/)).toBeNull();
});
