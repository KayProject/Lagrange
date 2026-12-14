import type { NextConfig } from "next";

// Built as static files into out/, which the Lagrange API serves. In development, /api goes to the API on 8600.
const dev = process.env.NODE_ENV === "development";
const config: NextConfig = {
  output: dev ? undefined : "export",
  images: { unoptimized: true },
  ...(dev ? { rewrites: async () => [{ source: "/api/:path*", destination: "http://127.0.0.1:8600/api/:path*" }] } : {}),
};
export default config;
