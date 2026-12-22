import { defineConfig } from "vite"
export default defineConfig({
  server: {
    fs: { deny: [".env", ".env.*", "*.{crt,pem}", "**/.git/**", "**/*.sqlite*"] },
    proxy: { "/api": { target: "http://127.0.0.1:8000", ws: true } },
  },
})
