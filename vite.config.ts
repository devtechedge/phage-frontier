import { defineConfig } from "vite";

function chunkFor(id: string): string | undefined {
  if (!id.includes("node_modules")) return undefined;
  if (id.includes("/three/") || id.includes("three-stdlib")) return "three-vendor";
  return undefined;
}

export default defineConfig({
  base: "./",
  server: { host: "127.0.0.1", port: 5173 },
  preview: { host: "127.0.0.1", port: 4173 },
  build: {
    target: "es2022",
    // Hashed JS/CSS lives under /static so Vercel can cache it immutably
    // without caching the unhashed GLBs and manifest under /assets.
    assetsDir: "static",
    chunkSizeWarningLimit: 1200,
    assetsInlineLimit: 4096,
    rollupOptions: {
      output: {
        manualChunks: chunkFor,
      },
    },
  },
});
