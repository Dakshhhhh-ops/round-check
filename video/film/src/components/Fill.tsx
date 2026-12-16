import React from "react";
import { AbsoluteFill, useVideoConfig } from "remotion";
import type { TransitionPresentation, TransitionPresentationComponentProps } from "@remotion/transitions";
import { T } from "../theme";

/** The film's signature transition, "the fill": the liquid rises through the frame carrying the next scene.
 *  Below the wobbling meniscus is the new scene (blue-tinted, clearing as it settles); above it the old scene stays.
 *  Graduation ticks ride on the surface like the inside of a measuring cylinder. Pair with the pour-into-tink SFX. */
type P = Record<string, never>;

const FillPresentation: React.FC<TransitionPresentationComponentProps<P>> = ({ children, presentationProgress: p, presentationDirection }) => {
  const { width: W, height: H } = useVideoConfig();
  if (presentationDirection === "exiting") return <AbsoluteFill>{children}</AbsoluteFill>;
  const lvl = H * (1.06 - 1.12 * p); // surface y: from below the frame to above it
  const amp = 22 * Math.sin(Math.PI * p);
  const N = 32;
  const pts = Array.from({ length: N + 1 }, (_, i) => {
    const x = (W * i) / N;
    return [x, lvl + Math.sin(i * 0.55 + p * 14) * amp * 0.6 + Math.sin(i * 0.21 - p * 9) * amp * 0.4] as const;
  });
  const clip = `polygon(${pts.map(([x, y]) => `${x}px ${y}px`).join(",")}, ${W}px ${H}px, 0px ${H}px)`;
  const tint = Math.max(0, 0.42 * (1 - p * 1.1));
  return (
    <AbsoluteFill>
      <AbsoluteFill style={{ clipPath: clip }}>
        {children}
        <AbsoluteFill style={{ backgroundColor: T.accent, opacity: tint }} />
      </AbsoluteFill>
      <svg width={W} height={H} style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
        <path d={`M${pts.map(([x, y]) => `${x},${y}`).join(" L")}`} stroke="#ffffff" strokeWidth={5} fill="none" opacity={0.9} />
        <path d={`M${pts.map(([x, y]) => `${x},${y + 10}`).join(" L")}`} stroke={T.accent} strokeWidth={3} fill="none" opacity={0.6} />
        {Array.from({ length: 12 }, (_, i) => {
          const x = 80 + i * ((W - 160) / 11);
          const y = pts[Math.round((x / W) * N)][1];
          return <line key={i} x1={x} x2={x} y1={y - (i % 3 === 0 ? 30 : 16)} y2={y} stroke={T.fg} strokeOpacity={0.5} strokeWidth={3} />;
        })}
      </svg>
    </AbsoluteFill>
  );
};

export const fill = (): TransitionPresentation<P> => ({ component: FillPresentation, props: {} as P });
