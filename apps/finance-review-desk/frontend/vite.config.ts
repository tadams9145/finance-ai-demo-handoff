import { defineConfig } from "vite";

export default defineConfig({
  server: { host: "127.0.0.1", port: 8845, strictPort: true },
  build: {
    sourcemap: false,
    rollupOptions: {
      onwarn(warning, warn) {
        if (
          warning.code === "MODULE_LEVEL_DIRECTIVE" &&
          warning.message.includes('"use client"')
        )
          return;
        warn(warning);
      },
    },
  },
});
