import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

// Routes that should redirect authenticated users to dashboard (cookie-based)
const AUTH_ROUTE_PREFIXES = ["/login", "/register", "/forgot-password", "/reset-password"];

function getTokenFromCookie(request: NextRequest): string | null {
  // Check for HttpOnly cookie (set server-side on login, future enhancement)
  const cookieToken = request.cookies.get("aura-access-token")?.value;
  if (cookieToken) return cookieToken;

  // Note: localStorage is not accessible in middleware (edge runtime).
  // Token auth in middleware requires cookie-based storage.
  // Client-side dashboard layout handles redirect for localStorage-based tokens.
  return null;
}

function isAuthRoute(pathname: string): boolean {
  return AUTH_ROUTE_PREFIXES.some((prefix) => pathname.startsWith(prefix));
}

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // Always allow Next.js internals, static files, and API routes
  if (
    pathname.startsWith("/_next") ||
    pathname.startsWith("/favicon") ||
    pathname.startsWith("/api/") ||
    pathname.includes(".")
  ) {
    return NextResponse.next();
  }

  const token = getTokenFromCookie(request);

  // Redirect cookie-authenticated users away from auth pages
  if (token && isAuthRoute(pathname)) {
    return NextResponse.redirect(new URL("/dashboard", request.url));
  }

  // For protected routes with a valid cookie token, allow through.
  // If no cookie but localStorage token exists, client-side DashboardLayout handles auth.
  // For SSR-level protection, set an HttpOnly cookie on login (future enhancement).

  return NextResponse.next();
}

export const config = {
  matcher: [
    "/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp)$).*)",
  ],
};
