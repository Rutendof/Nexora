import type { NextConfig } from "next";

/**
 * The API is proxied through this app's own origin.
 *
 * The session cookie is HttpOnly, so it belongs to whichever domain set it.
 * Calling the API domain directly made it a third-party cookie: the Next
 * middleware could not read it (so every protected route bounced back to
 * /login), and mobile browsers block third-party cookies outright.
 *
 * Routing /api/* through here means the browser sees one origin, the cookie
 * is first-party, and the middleware and the API agree about who is signed
 * in.
 */
const apiTarget =
  process.env.API_PROXY_TARGET ?? "http://localhost:8010";

const nextConfig: NextConfig = {
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${apiTarget}/:path*`,
      },
    ];
  },
};

export default nextConfig;
