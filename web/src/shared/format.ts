export const DESIGNS = ["keyword_flow", "llm_every_turn", "llm_no_guard", "compiled", "compiled_untuned", "compiled_no_guard", "compiled_fifo"] as const;

export const LABEL: Record<string, string> = {
  keyword_flow: "Keyword flow (today)",
  llm_every_turn: "LLM on every message",
  llm_no_guard: "LLM, no guard",
  compiled: "Compiled agent",
  compiled_untuned: "Compiled, default thresholds",
  compiled_no_guard: "Compiled, no guard",
  compiled_fifo: "Compiled, arrival order",
};

export const FAMILY: Record<string, "today" | "llm" | "code"> = {
  keyword_flow: "today", llm_every_turn: "llm", llm_no_guard: "llm",
  compiled: "code", compiled_untuned: "code", compiled_no_guard: "code", compiled_fifo: "code",
};

export const pct = (v: number | null | undefined, d = 1) => (v == null ? "–" : `${(100 * v).toFixed(d)}%`);
export const eur = (v: number | null | undefined) => (v == null ? "–" : `${v < -0.5 ? "−" : ""}€${Math.abs(Math.round(v)).toLocaleString("en-GB")}`);
export const num = (v: number | null | undefined, d = 2) => (v == null ? "–" : v.toLocaleString("en-GB", { maximumFractionDigits: d, minimumFractionDigits: d }));
export const secs = (v: number | null | undefined) => (v == null ? "–" : v < 1 ? `${Math.round(v * 1000)} ms` : `${v.toFixed(1)} s`);

export const ROUTE_LABEL: Record<string, string> = { det: "answered in code", llm: "LLM", rule: "keyword rule", none: "no reply" };
export const ACTION_LABEL: Record<string, string> = {
  send_offer: "sent the offer", answer_product: "answered from the catalog", answer_faq: "answered from the FAQ",
  check_order: "looked up the order", handoff: "passed to the team", reply_thanks: "said thanks", ask_for_keyword: "asked for the keyword",
  ignore: "ignored",
};
