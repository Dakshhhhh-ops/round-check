import fs from "fs";
import path from "path";
import { Config } from "@remotion/cli/config";

Config.setVideoImageFormat("jpeg");
Config.setJpegQuality(92);
Config.setPixelFormat("yuv420p");
Config.setColorSpace("bt709"); // one colourspace for every part, or joins reset the filters
Config.setChromiumOpenGlRenderer("angle"); // 3D scenes need WebGL; try "swangle" on a headless box
Config.setConcurrency(null);

// v2 beat timing is written by the script agent to video/v2/timing.json; until it exists the film uses BEATS.md times.
const timing = path.resolve(process.cwd(), "../v2/timing.json");
Config.overrideWebpackConfig((c) => ({
  ...c,
  resolve: { ...c.resolve, alias: { ...(c.resolve?.alias as object), "@v2timing": fs.existsSync(timing) ? timing : path.resolve(process.cwd(), "src/v2/timing.fallback.json") } },
}));
