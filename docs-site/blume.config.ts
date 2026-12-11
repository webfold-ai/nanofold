import { defineConfig } from "blume";
import { openapi } from "blume/reference";

// Static output: `blume build` writes plain HTML, CSS and the local search
// index to dist/, which any static host (Cloudflare Pages included) serves.
// No deployment adapter is needed for that -- naming a host adapter from
// blume/deploy switches the build to server rendering instead.
export default defineConfig({
  reference: [openapi({ spec: "./openapi/nanofold.openapi.json" })],
});
