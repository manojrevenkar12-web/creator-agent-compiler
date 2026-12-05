import type { Split } from "../../shared/types";
import { eur, num } from "../../shared/format";
import styles from "./Spike.module.css";

const W = 720, H = 240, PAD = { l: 44, r: 12, t: 16, b: 30 };

/** One viral Reel: comments needing a private reply arrive far faster than Meta lets anyone answer them. */
export function Spike({ s }: { s: Split }) {
  const ser = s.series?.compiled;
  if (!ser) return <p className="muted">No viral series in this report.</p>;
  const n = ser.arrivals.length;
  const cap = (750 / 60) * ser.bucket_min;
  const top = Math.max(...ser.arrivals, ...ser.backlog, cap);
  const step = top > 600 ? 250 : top > 300 ? 100 : 50;
  const ymax = Math.ceil((top * 1.05) / step) * step;
  const yt = Array.from({ length: Math.round(ymax / step) }, (_, k) => (k + 1) * step);
  const x = (i: number) => PAD.l + (i / n) * (W - PAD.l - PAD.r);
  const y = (v: number) => H - PAD.b - (v / ymax) * (H - PAD.t - PAD.b);
  const line = (vals: number[]) => vals.map((v, i) => `${i ? "L" : "M"}${x(i + 0.5).toFixed(1)},${y(v).toFixed(1)}`).join("");
  const bw = (W - PAD.l - PAD.r) / n - 2;
  const pr = s.paired.priority_vs_fifo_viral;
  const v = s.by_scenario.viral;
  const ticks = [0, 2, 4, 6, 8, 10, 12];

  return (
    <div className={styles.wrap}>
      <figure className={styles.fig} aria-label="Viral Reel: arrivals, replies and backlog">
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Comments needing a reply per 15 minutes, replies sent, and the backlog, over the first 12 hours">
          {yt.map((t) => (
            <g key={t}>
              <line x1={PAD.l} x2={W - PAD.r} y1={y(t)} y2={y(t)} className={styles.grid} />
              <text x={PAD.l - 6} y={y(t) + 4} textAnchor="end" className={styles.tick}>{t}</text>
            </g>
          ))}
          {ser.arrivals.map((a, i) => <rect key={i} x={x(i) + 1} y={y(a)} width={Math.max(bw, 1)} height={H - PAD.b - y(a)} rx={2} className={styles.bar} />)}
          <line x1={PAD.l} x2={W - PAD.r} y1={y(cap)} y2={y(cap)} className={styles.cap} />
          <text x={W - PAD.r} y={y(cap) - 6} textAnchor="end" className={styles.capLabel}>Meta cap: 750 an hour</text>
          <path d={line(ser.backlog)} className={styles.backlog} />
          <path d={line(ser.sent)} className={styles.sent} />
          {ticks.map((h) => <text key={h} x={x((h * 60) / ser.bucket_min)} y={H - 8} textAnchor="middle" className={styles.tick}>{h} h</text>)}
        </svg>
        <figcaption className={styles.key}>
          <span><i className={styles.kBar} />comments needing a private reply, per 15 min</span>
          <span><i className={styles.kSent} />replies sent</span>
          <span><i className={styles.kBacklog} />still waiting</span>
        </figcaption>
      </figure>
      <dl className={styles.facts}>
        <div><dt>Buyers first, praise last</dt><dd className="num">{pr.mean >= 0 ? "+" : ""}{eur(pr.mean)} per 1k</dd><p>than arrival order on the same spike ({eur(pr.lo)} to {eur(pr.hi)}, {Math.round(pr.share_positive * pr.runs)} of {pr.runs} runs)</p></div>
        <div><dt>Slowest comment replies</dt><dd className="num">{num(v.compiled.comment_reply_p95_min as number, 0)} min</dd><p>95th percentile, compiled agent, viral Reel</p></div>
        <div><dt>Today's keyword flow</dt><dd className="num">{eur(v.keyword_flow.net_eur_per_1k as number)} per 1k</dd><p>against {eur(v.compiled.net_eur_per_1k as number)} for the compiled agent on the same viral Reels</p></div>
      </dl>
    </div>
  );
}
