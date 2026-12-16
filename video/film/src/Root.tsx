import React from "react";
import { Composition, Still } from "remotion";
import { FilmV2, v2Frames } from "./v2/FilmV2";
import { Thumbnail } from "./Thumbnail";

// v1 (pale) was rejected; its scene files stay in src/scenes for reference but are not registered.
export const Root: React.FC = () => (
  <>
    <Composition id="Film" component={FilmV2} fps={30} width={1920} height={1080} durationInFrames={v2Frames(30)} />
    <Still id="Thumbnail" component={Thumbnail} width={1280} height={720} />
  </>
);
