import type { MetadataRoute } from "next";

export const dynamic = "force-static";

const site = "https://lagrange.namite.xyz";

export default function sitemap(): MetadataRoute.Sitemap {
  return ["", "/terms", "/privacy", "/cookies"].map((path) => ({ url: `${site}${path}` }));
}
