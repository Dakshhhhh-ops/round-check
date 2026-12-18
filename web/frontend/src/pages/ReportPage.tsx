import { useEffect } from "react";
import { api, type AiCall, type ApiError, type ReportView } from "../api";
import { Details } from "../components/Details";
import { GuessVsMaths, type Unit } from "../components/GuessVsMaths";
import { formatEur } from "../components/Money";
import { Source } from "../components/Source";
import { TERM_PLAIN, termLabel } from "../plain";
import { useLoad, useReading } from "../useLoad";
import { CounterOffers } from "./CounterOffers";
import { FeedbackCard } from "./FeedbackCard";
import { OpenPoints } from "./OpenPoints";
import { SignCard } from "./SignCard";
import { WhatIfPanel } from "./WhatIfPanel";
import { Failure, Loading, PageHead, ReadingLine, type PageProps } from "./common";

const LABELS = ["You give up", "You take home at a €20M sale", "The money lasts"]; // order of guess_gaps: dilution, payout, runway

type LeftOut = ReportView["not_included"];
const ClauseList = ({ items }: { items: LeftOut }) => (
  <ul>{items.map((c, i) => <li key={i}><strong>{c.title}</strong>. <q>{c.quote}</q> <Source doc="term" page={c.page} quote={c.quote} /></li>)}</ul>
);

function Headline({ r }: { r: ReportView }) {
  const sm = r.summary, d = Math.round(sm.standard_terms_delta_20m ?? 0);
  const rest = sm.not_costed.length ? ` We could not put a price on: ${sm.not_costed.join(", ")}.` : "";
  const left = r.not_included.filter((c) => c.can_change_payout).length;
  const warn = left ? ` Your term sheet also has ${left} clause${left === 1 ? "" : "s"} we cannot calculate: see “Not included in these numbers” below.` : "";
  if (d > 0) return <PageHead title={<>Unusual clauses cost you <strong>{formatEur(d)}</strong></>} lede={`That is how much more ${r.holder} would take home at a €20 million sale with the usual terms.${rest}`} />;
  if (d < 0) return <PageHead title={<>These terms are worth <strong>{formatEur(-d)}</strong> more to you than the usual ones</>} lede={`For ${r.holder}, at a €20 million sale.${rest}${warn}`} />;
  return <PageHead title={sm.differing_clauses ? "The unusual clauses cost you nothing at a €20M sale" : left ? "The clauses we can calculate are standard" : "Every clause we checked is standard"} lede={sm.differing_clauses ? `${sm.differing_clauses} still differ from the usual terms and may matter in other cases.${rest}${warn}` : warn.trim() || "Nothing here costs you more than the usual terms."} />;
}

type Props = PageProps & { onCalls: (c: AiCall[]) => void };

export function ReportPage(props: Props) {
  const view = useReading(api.report);
  useEffect(() => { if (view.data) props.refresh(); }, [!!view.data]); // eslint-disable-line react-hooks/exhaustive-deps
  if (view.reading && !view.error) return <ReadingLine reading={view.reading} group="deck" reload={view.reload} />;
  if (view.loading && !view.data) return <Loading>Writing your report…</Loading>;
  if (!view.data) return <Failure error={view.error!} onRetry={view.reload} />;
  return <Report {...props} view={{ ...view, data: view.data }} />;
}

// its own component: clauses and conflicts are asked for only once the deck has been read
function Report({ view, refresh, go, onCalls }: Props & { view: { data: ReportView; error: ApiError | null; reload: () => Promise<void> } }) {
  const clauses = useLoad(api.clauses);
  const conflicts = useLoad(api.conflicts);
  useEffect(() => { onCalls(view.data.ai_calls); }, [view.data, onCalls]);
  const r = view.data, m = r.measured;
  const saved = async () => { await Promise.all([view.reload(), refresh()]); };
  const pays = r.not_included.filter((c) => c.can_change_payout), others = r.not_included.filter((c) => !c.can_change_payout);
  const times = m.steps.filter((x) => x.minutes !== null);

  return (
    <div className="page" data-page="report">
      <Headline r={r} />
      {view.error && <Failure error={view.error} onRetry={view.reload} />}
      <div className="results">
        {r.guess_gaps.map((g, i) => <GuessVsMaths key={g.metric} label={LABELS[i] ?? g.metric} guess={g.guess} maths={g.maths} unit={g.unit as Unit} />)}
      </div>
      <p className="muted">
        {r.summary.example_note && <>{r.summary.example_note} </>}
        {m.founder_minutes !== null && <>It took you {m.founder_minutes < 1 ? "less than a minute" : `${Math.round(m.founder_minutes)} minute${Math.round(m.founder_minutes) === 1 ? "" : "s"}`} to get here. </>}
        {m.resumed && <>You continued from a saved file, so your time was not measured. </>}
        <button type="button" className="link" onClick={() => go(3)}>How we got these numbers</button>
      </p>

      <OpenPoints points={r.open_points} onSaved={saved} />
      <CounterOffers onDecided={saved} />
      <WhatIfPanel onDecided={saved} />

      {pays.length > 0 && (
        <section aria-labelledby="left-out">
          <h2 id="left-out">Not included in these numbers</h2>
          <p>Your term sheet also says this. It can change what you are paid, and Round Check does not calculate it. Ask your lawyer what it means for you.</p>
          <ClauseList items={pays} />
        </section>
      )}

      <SignCard before={r.sign_before} after={r.sign_after?.answer} onSaved={view.reload} />

      <section aria-labelledby="take">
        <h2 id="take">Take it with you</h2>
        <p>The list to bring to your investor or lawyer, and a full record of every value, quote and decision.</p>
        <div className="row">
          <a className="btn btn-primary" href={api.downloadUrl("negotiate.md")} download>Download my list</a>
          <a className="btn btn-secondary" href={api.downloadUrl("log.json")} download>Download the full record</a>
        </div>
        <Details summary="Read the list here"><pre>{r.negotiate_markdown}</pre></Details>
      </section>

      <section aria-labelledby="also">
        <h2 id="also">Also checked</h2>
        {clauses.error && <Failure error={clauses.error} onRetry={clauses.reload} />}
        {clauses.data && clauses.data.matching.length > 0 && (
          <Details summary={`${clauses.data.matching.length} clauses that match the usual terms`}>
            <ul>{clauses.data.matching.map((c) => <li key={c.clause}><strong>{c.clause}</strong>{c.page && <span className="muted">, page {c.page}</span>}. {c.what_changes}</li>)}</ul>
          </Details>
        )}
        {others.length > 0 && (
          <Details summary={`${others.length} other clause${others.length === 1 ? "" : "s"} we did not use`}>
            <p>We look for wording, so this list can miss something. Read the whole document before you sign.</p>
            <ClauseList items={others} />
          </Details>
        )}
        {r.unchecked_terms.length > 0 && (
          <Details summary={`${r.unchecked_terms.length} terms you did not check`}>
            <p>They do not change your numbers. To check one, open <button type="button" className="link" onClick={() => go(2)}>your terms</button>.</p>
            <ul>{r.unchecked_terms.map((t) => <li key={t.document + t.key}><strong>{termLabel(t.label)}</strong>: {t.value === null ? "not found" : typeof t.value === "boolean" ? (t.value ? "yes" : "no") : t.key === "instrument" ? String(t.value).replace("safe_post", "post-money SAFE").replace("safe_pre", "pre-money SAFE").replace("priced", "priced round") : String(t.value).replace(/_/g, " ")} <span className="muted">({t.document}{t.page ? `, page ${t.page}` : ""})</span>. {TERM_PLAIN[t.key]}</li>)}</ul>
          </Details>
        )}
        {conflicts.error && <Failure error={conflicts.error} onRetry={conflicts.reload} />}
        {conflicts.data && !conflicts.data.deck_uploaded && <p className="muted">No pitch deck was added, so there was nothing to compare with your model.</p>}
        {conflicts.data && conflicts.data.not_checked.length > 0 && (
          <Details summary={`${conflicts.data.not_checked.length} deck claims we could not check`}><ul>{conflicts.data.not_checked.map((n) => <li key={n}>{n}</li>)}</ul></Details>
        )}
        {times.length > 0 && <Details summary="Your time, step by step"><ul>{times.map((x) => <li key={x.step}>{x.step}: {x.minutes! < 1 ? "under a minute" : `${x.minutes!.toFixed(1)} minutes`}</li>)}</ul><p className="muted">{m.founder_actions} checks and decisions so far. Measured from your files being read to this report opening.</p></Details>}
      </section>

      <FeedbackCard saved={r.feedback} onSaved={view.reload} />
    </div>
  );
}
