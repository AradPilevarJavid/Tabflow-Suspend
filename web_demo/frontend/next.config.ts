import type { NextConfig } from "next";

const api = new URL(process.env.TABFLOW_API_ORIGIN ?? "http://127.0.0.1:8000");
if (!/^https?:$/.test(api.protocol) || api.username || api.password || api.pathname !== "/" || api.search || api.hash) {
  throw new Error("TABFLOW_API_ORIGIN must be an HTTP(S) origin without credentials or a path");
}

const isStaticExport = process.env.TABFLOW_STATIC_EXPORT === "1";

const config: NextConfig = isStaticExport
  ? {
      poweredByHeader: false,
      output: "export",
    }
  : {
      poweredByHeader: false,
      async rewrites() {
        return [
          { source: "/api/sessions", destination: `${api.origin}/api/sessions` },
          { source: "/api/sessions/:id/state", destination: `${api.origin}/api/sessions/:id/state` },
          { source: "/api/sessions/:id/commands", destination: `${api.origin}/api/sessions/:id/commands` },
        ];
      },
    };

export default config;
