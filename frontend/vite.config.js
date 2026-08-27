import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev proxy target for the SuperDocs FastAPI backend (documented port).
const apiProxyTarget = "http://127.0.0.1:8000";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      // The frontend calls same-origin "/api/..."; Vite forwards these to
      // the backend and strips the "/api" prefix so backend routes like
      // /runs and /health match. Keeping requests same-origin avoids CORS
      // in development.
      "/api": {
        target: apiProxyTarget,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});
