import { useState } from "react";
import { GUIDE, STEPS } from "../plain";

/** The recorded walkthrough, then the same steps in words. Without the video file only the words are left. */
export function HowItWorks({ step }: { step: number }) {
  const [missing, setMissing] = useState(false);
  return (
    <>
      {!missing && (
        <video className="demo" controls playsInline preload="none" poster="/demo/demo.jpg" src="/demo/demo.mp4" aria-label="Walkthrough of the sample company, without sound" onError={() => setMissing(true)}>
          {/* captions are burned in, so the track is there to switch on, never on by default */}
          <track kind="captions" srcLang="en" label="English" src="/demo/demo.vtt" />
        </video>
      )}
      <ol className="guide">{STEPS.map((s, i) => <li key={s} aria-current={i === step ? "step" : undefined}><strong>{s}</strong>{i === step && <span className="muted"> (you are here)</span>}<br />{GUIDE[s]}</li>)}</ol>
    </>
  );
}
