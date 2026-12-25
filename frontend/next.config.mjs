/** @type {import('next').NextConfig} */
const config = {
  devIndicators: false,
  async rewrites() {
    const apiOrigin = process.env.DOCWEFT_API_ORIGIN ?? "http://127.0.0.1:8000";
    return [{ source: "/api/:path*", destination: `${apiOrigin}/api/:path*` }];
  },
};

export default config;
