import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Bundle a minimal server into .next/standalone for the Docker image
  output: "standalone",
  cacheComponents: true,
  partialPrefetching: true,
};

export default nextConfig;
