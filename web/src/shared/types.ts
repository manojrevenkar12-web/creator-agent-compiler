export type Design = Record<string, number | null> & {
  funnel?: Record<string, number>;
  money?: Record<string, number>;
};

export interface Trace {
  text: string; channel: string; intent: string; route: string; action: string; grade: string;
  guard: string | null; delay_min: number | null; lost: boolean; eur: number;
}

export interface Paired { mean: number; lo: number; hi: number; runs: number; share_positive: number }

export interface Split {
  split: string;
  seeds: number[];
  campaigns: string[];
  messages: number;
  designs: Record<string, Design>;
  by_scenario: Record<string, Record<string, Record<string, number | null>>>;
  paired: Record<string, Paired>;
  proxy: { tau_mean: number; blind_spot_share: number; by_design: Record<string, { proxy: number; violation_rate: number; net_eur_per_1k: number }> };
  load: Record<string, any>;
  sensitivity: Record<string, number>[];
  traces: Record<string, Trace[]> | null;
  series: Record<string, { bucket_min: number; arrivals: number[]; sent: number[]; backlog: number[] }>;
}

export interface BenchRow { index: string; param: string; recall: number; p50_ms: number; p95_ms: number; distances_per_query: number; mb: number; build_s: number }

export interface Claim { id: string; claim: string; value: number | null; against: number | null; passed: boolean }

export interface Report {
  primary: "dev" | "heldout";
  dev: Split;
  heldout: Split | null;
  bench: { k: number; sizes: { n: number; rows: BenchRow[] }[] } | null;
  claims: Claim[];
  specs: Record<string, { creator: string; keyword: string; task: string; split: string }>;
}
