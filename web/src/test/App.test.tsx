import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "../app/App";
import fixture from "./report.fixture.json";

const serve = (body: unknown, status = 200) =>
  vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(JSON.stringify(body), { status }))));

afterEach(() => vi.unstubAllGlobals());

describe("console", () => {
  it("shows a loading state first", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {})));
    render(<App />);
    expect(screen.getByRole("status", { name: "Loading the report" })).toBeInTheDocument();
  });

  it("explains an error and retries", async () => {
    serve({}, 500);
    render(<App />);
    expect(await screen.findByRole("alert")).toHaveTextContent("did not load");
    serve(fixture);
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("heading", { level: 1 })).toBeInTheDocument();
  });

  it("shows an empty state before any run", async () => {
    serve({ primary: "dev" });
    render(<App />);
    expect(await screen.findByText("No results yet")).toBeInTheDocument();
  });

  it("labels every design, whatever the measure", async () => {
    serve(fixture);
    render(<App />);
    await screen.findByRole("heading", { level: 1 });
    const fig = screen.getByRole("figure", { name: "Designs compared" });
    await userEvent.click(within(fig).getByRole("radio", { name: "Rule broken" }));
    ["Keyword flow (today)", "LLM on every message", "Compiled agent", "LLM, no guard"].forEach((l) => expect(within(fig).getByText(l)).toBeInTheDocument());
  });

  it("switches between held-out and development creators", async () => {
    serve(fixture);
    render(<App />);
    await screen.findByRole("heading", { level: 1 });
    const dev = screen.getByRole("radio", { name: "Development creators" });
    await userEvent.click(dev);
    expect(dev).toHaveAttribute("aria-checked", "true");
    expect(screen.getByRole("list", { name: /Messages from a viral Reel/ }).children.length).toBeGreaterThan(0);
  });

  it("keeps failed claims visible", async () => {
    serve(fixture);
    render(<App />);
    await screen.findByRole("heading", { level: 1 });
    const failed = fixture.claims.filter((c: { passed: boolean }) => !c.passed).length;
    expect(screen.queryAllByLabelText("failed")).toHaveLength(failed);
  });

  it("changes catalog size in the search benchmark", async () => {
    serve(fixture);
    render(<App />);
    await screen.findByRole("heading", { level: 1 });
    const tab = screen.getByRole("tab", { name: /40,000 items/ });
    await userEvent.click(tab);
    expect(tab).toHaveAttribute("aria-selected", "true");
  });
});
