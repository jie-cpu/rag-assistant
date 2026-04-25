/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  serverRuntimeConfig: {
    // for next server
    apiUrl: process.env.NEXT_PUBLIC_API_URL,
  },
  publicRuntimeConfig: {
    // will be available on both server and client
    apiUrl: process.env.NEXT_PUBLIC_API_URL,
  },
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: 'https://rag-backend-z3ojs3azpa-ey.a.run.app/api/:path*',
      },
    ]
  },
  async headers() {
    return [
      {
        source: '/:path*',
        headers: [
          {
            key: 'Content-Security-Policy',
            value: 'upgrade-insecure-requests; block-all-mixed-content',
          },
        ],
      },
    ]
  },
}

module.exports = nextConfig
