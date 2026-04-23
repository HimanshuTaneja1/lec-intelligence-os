import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Development mode: proxy API requests to backend
  ...(process.env.NODE_ENV === "development" && {
    rewrites: async () => {
      return {
        beforeFiles: [
          {
            source: "/api/:path*",
            destination: `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}/:path*`,
          },
        ],
      };
    },
  }),
};

export default nextConfig;
