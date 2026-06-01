"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/store/auth.store";
import { DashboardLayout } from "@/components/common/layout/dashboard-layout";
import Loading from "@/app/loading";

interface DashboardRootLayoutProps {
  children: React.ReactNode;
}

export default function DashboardRootLayout({ children }: DashboardRootLayoutProps) {
  const router = useRouter();
  const { isAuthenticated, isLoading, _hasHydrated } = useAuthStore();

  useEffect(() => {
    if (_hasHydrated && !isLoading && !isAuthenticated) {
      router.replace("/login");
    }
  }, [_hasHydrated, isAuthenticated, isLoading, router]);

  // Show loading while hydrating from localStorage
  if (!_hasHydrated || isLoading) {
    return <Loading />;
  }

  // Don't render dashboard content if not authenticated
  if (!isAuthenticated) {
    return <Loading />;
  }

  return <DashboardLayout>{children}</DashboardLayout>;
}
