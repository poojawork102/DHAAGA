/** @type {import('next').NextConfig} */
// The browser only talks to this website. Requests to /api/* are forwarded to the DHAAGA API
// (API_ORIGIN), so there is one address, no cross-site requests and no CORS to get wrong.
const API_ORIGIN = (process.env.API_ORIGIN || "http://127.0.0.1:8000").replace(/\/$/, "");

const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  devIndicators: false,
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API_ORIGIN}/:path*` }];
  },
};
export default nextConfig;
