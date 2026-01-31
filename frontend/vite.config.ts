import path from "path";
import { fileURLToPath } from "url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  server: {
    proxy: {
      // Same-origin API in dev. Keep Host as localhost:5173 so Flask session cookie is set for 5173 and sent on later requests.
      "/api": { target: "http://localhost:5000", changeOrigin: false },
    },
  },
});
