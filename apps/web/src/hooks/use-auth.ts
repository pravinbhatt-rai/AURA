"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { useAuthStore } from "@/store/auth.store";
import { authService } from "@/services/auth.service";
import { userService } from "@/services/user.service";
import type { LoginRequest, RegisterRequest } from "@/types";
import type { ApiError } from "@/types";

export function useAuth() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { user, isAuthenticated, isLoading, setUser, setTokens, logout: storeLogout } = useAuthStore();

  // After getting tokens, fetch the actual user profile
  async function handleAuthSuccess(accessToken: string, refreshToken: string, greeting: string) {
    setTokens(accessToken, refreshToken);
    try {
      const me = await userService.getMe();
      if (me) {
        setUser(me);
        toast.success(`${greeting}, ${me.firstName ?? 'there'}!`);
      } else {
        toast.success(greeting);
      }
    } catch {
      toast.success(greeting);
    }
    router.push("/dashboard");
  }

  const loginMutation = useMutation({
    mutationFn: (data: LoginRequest) => authService.login(data),
    onSuccess: (res) => handleAuthSuccess(res.accessToken, res.refreshToken, "Welcome back"),
    onError: (error: ApiError) => {
      toast.error(error.message ?? "Login failed. Please try again.");
    },
  });

  const registerMutation = useMutation({
    mutationFn: (data: RegisterRequest) => authService.register(data),
    onSuccess: (res) => handleAuthSuccess(res.accessToken, res.refreshToken, "Account created! Welcome to Aura"),
    onError: (error: ApiError) => {
      toast.error(error.message ?? "Registration failed. Please try again.");
    },
  });

  const logoutMutation = useMutation({
    mutationFn: async () => {
      const { refreshToken } = useAuthStore.getState();
      if (refreshToken) {
        await authService.logout(refreshToken);
      }
    },
    onSettled: () => {
      storeLogout();
      queryClient.clear();
      toast.success("You have been signed out.");
      router.push("/login");
    },
  });

  return {
    user,
    isAuthenticated,
    isLoading,
    login: loginMutation.mutate,
    loginAsync: loginMutation.mutateAsync,
    register: registerMutation.mutate,
    registerAsync: registerMutation.mutateAsync,
    logout: logoutMutation.mutate,
    isLoginPending: loginMutation.isPending,
    isRegisterPending: registerMutation.isPending,
    isLogoutPending: logoutMutation.isPending,
    loginError: loginMutation.error as ApiError | null,
    registerError: registerMutation.error as ApiError | null,
  };
}
