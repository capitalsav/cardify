import { fileURLToPath } from "node:url";

import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: {
    // Understand the "@/*" imports from tsconfig.json (built into Vite 8)
    tsconfigPaths: true,
    alias: {
      // `import "server-only"` throws outside Next's server build. Tests run
      // our server code in plain Node, so they get the package's empty
      // variant: the same file Next itself uses on the server.
      "server-only": fileURLToPath(
        new URL("./node_modules/server-only/empty.js", import.meta.url),
      ),
    },
  },
  test: {
    // src/lib code runs on the server: plain Node, no browser DOM
    environment: "node",
    include: ["src/**/*.test.ts"],
    // Undo vi.spyOn / vi.stubGlobal / vi.stubEnv after each test, so tests
    // can't leak fakes or environment variables into each other
    restoreMocks: true,
    unstubGlobals: true,
    unstubEnvs: true,
  },
});
