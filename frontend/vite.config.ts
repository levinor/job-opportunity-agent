import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Development: `npm run dev` serves the UI on :5173 and proxies the API to the
// FastAPI backend (python run.py --no-sync --no-browser). Production: the build
// in dist/ is served by the backend itself.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
