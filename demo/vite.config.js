import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The page policy allows no connection, no inline script and no data address for scripts.
export default defineConfig({ plugins: [react()], build: { modulePreload: { polyfill: false }, assetsInlineLimit: 0 } });
