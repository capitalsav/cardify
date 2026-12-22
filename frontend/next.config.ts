import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Bundle a minimal server into .next/standalone for the Docker image
  output: "standalone",
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      // Tailwind CSS: generate the utility classes used in the code
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
      },
    },
  },
};

export default nextConfig;
