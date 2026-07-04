import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Configuration Vite : base relative pour le packaging Electron (file://),
// serveur de dev sur le port fixe attendu par electron:dev.
export default defineConfig({
  plugins: [react()],
  base: "./",
  server: {
    port: 5173,
    strictPort: true,
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
});
