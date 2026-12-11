import { defineConfig } from "blume";
import { cloudflare } from "blume/deploy";

// Static output; the site URL is detected automatically on Cloudflare Pages.
// The request-time features (assistant, MCP server) stay off for this site.
export default defineConfig({
  deployment: cloudflare(),
});
