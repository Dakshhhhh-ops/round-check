import { useState, type ReactNode } from "react";
import { Button } from "./components/Button";
import { CallLog } from "./components/CallLog";
import { Card } from "./components/Card";
import { DecisionForm } from "./components/DecisionForm";
import { ErrorBanner } from "./components/ErrorBanner";
import { GuessVsMaths } from "./components/GuessVsMaths";
import { Money } from "./components/Money";
import { PayoutChart } from "./components/PayoutChart";
import { QuoteBlock } from "./components/QuoteBlock";
import { Stepper } from "./components/Stepper";
import { UploadDrop } from "./components/UploadDrop";
import { calls, company, guesses, maths, payouts, quote } from "./mock";

const Section = ({ name, children }: { name: string; children: ReactNode }) => (
  <section className="gallery-section"><span className="eyebrow">{name}</span>{children}</section>
);

/** Every component with sample-company data, for review and screenshots. */
export function Gallery() {
  const [step, setStep] = useState(2);
  const [confirmed, setConfirmed] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const [files, setFiles] = useState<string[]>(["term_sheet.pdf", "deck.pdf", "model.xlsx", "cap_table.csv"]);
  const [decision, setDecision] = useState("");

  return (
    <>
      <h1 className="page-title">Component gallery</h1>
      <p className="page-lede">{company}, the synthetic sample round: €2M at €8M pre, 1x participating preferred capped at 3x.</p>

      <Section name="Stepper"><Stepper current={step} unlocked={4} onGo={setStep} /></Section>

      <Section name="Buttons">
        <div className="row">
          <Button>Run the maths</Button><Button variant="secondary">Back</Button><Button variant="danger">Start over</Button>
          <Button loading>Reading term sheet</Button><Button variant="secondary" onClick={() => setDrawer(true)}>Open call log</Button>
        </div>
      </Section>

      <Section name="Money">
        <p style={{ fontSize: 20 }}>Payout at €20M exit: <Money value={maths.payout_20m} /> · short <Money value={maths.payout_20m} short /></p>
      </Section>

      <Section name="Upload">
        <Card title="Your files">
          <UploadDrop onFiles={(f) => setFiles((x) => [...x, ...f.map((y) => y.name)])} />
          <ul className="file-list">{files.map((f, i) => <li key={i}><span className="name">{f}</span><span className="muted num">ready</span></li>)}</ul>
        </Card>
      </Section>

      <Section name="Quote">
        <Card title="Investment amount" aside={<Money value={2_000_000} />}>
          <QuoteBlock {...quote} confirmed={confirmed} onConfirm={() => setConfirmed(true)} onEdit={() => setConfirmed(false)} />
        </Card>
      </Section>

      <Section name="Guess vs maths">
        <div className="grid-3">
          <GuessVsMaths label="Payout at €20M" guess={guesses.payout_20m} maths={maths.payout_20m} unit="eur" source="waterfall, code" />
          <GuessVsMaths label="Dilution" guess={guesses.dilution_pts} maths={maths.dilution_pts} unit="pts" />
          <GuessVsMaths label="Runway" guess={guesses.runway_months} maths={maths.runway_months} unit="months" source="model.xlsx Summary!B7" />
        </div>
      </Section>

      <Section name="Payout chart">
        <Card title="Your payout at five exits"><PayoutChart rows={payouts} /></Card>
      </Section>

      <Section name="Decision">
        <Card title="Conflict: ARR">
          <p className="page-lede" style={{ fontSize: 16, marginBottom: 16 }}>The deck says <Money value={600_000} />; the model says <Money value={456_000} />.</p>
          {decision ? <p role="status" className="delta-good">Recorded: {decision}</p> :
            <DecisionForm question="Which figure goes in the report?" cellChoice="deck" onSubmit={async (d) => setDecision(`${d.choice}: ${d.reason}`)}
              choices={[{ value: "model", label: "Model: €456,000 (Summary!B5)" }, { value: "deck", label: "Deck: €600,000 (page 4)" }, { value: "neither", label: "Neither, I will fix the source" }]} />}
        </Card>
      </Section>

      <Section name="Error">
        <ErrorBanner message="The free model did not answer in 30 seconds." nextStep="Your numbers are safe. Retry, or continue in No-LLM mode." action="Retry" onAction={() => undefined} />
      </Section>

      <Section name="Ledger table (scrolls inside card)">
        <Card title="Cap table" scroll>
          <table className="ledger">
            <thead><tr><th>Holder</th><th>Class</th><th>Shares</th><th>Invested</th><th>Before</th><th>After</th></tr></thead>
            <tbody>
              <tr><td>Founder A</td><td>common</td><td className="num">4,500,000</td><td className="num">€0</td><td className="num">45.0%</td><td className="num">32.4%</td></tr>
              <tr><td>Founder B</td><td>common</td><td className="num">4,500,000</td><td className="num">€0</td><td className="num">45.0%</td><td className="num">32.4%</td></tr>
              <tr><td>ESOP</td><td>pool</td><td className="num">1,000,000</td><td className="num">€0</td><td className="num">10.0%</td><td className="num">—</td></tr>
              <tr><td>Angel 1</td><td>SAFE</td><td className="num">—</td><td className="num">€250,000</td><td className="num">—</td><td className="num">—</td></tr>
            </tbody>
          </table>
        </Card>
      </Section>

      <CallLog open={drawer} usage={{ calls: 3, tokens: 6852, providers: ["groq", "openrouter"], cost_eur: 0 }} calls={calls} onClose={() => setDrawer(false)} />
    </>
  );
}
