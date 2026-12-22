import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Frontend 3011, backend 8011 (UC13). Other POCs: 3008/8008 FirstFix, 8003 Verity.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 3011,
    proxy: { "/api": "http://localhost:8011" },
  },
});
