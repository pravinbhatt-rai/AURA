"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { userService } from "@/services/user.service";
import { authService } from "@/services/auth.service";
import { queryKeys } from "@/lib/query-keys";
import { useAuthStore } from "@/store/auth.store";
import type { ApiError } from "@/types";
import type { UpdateProfileInput, ChangePasswordInput } from "@/lib/validations";

export function useCurrentUser() {
  const { isAuthenticated } = useAuthStore();

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: queryKeys.users.me,
    queryFn: () => userService.getMe(),
    enabled: isAuthenticated,
  });

  return {
    user: data,
    isLoading,
    error: error as ApiError | null,
    refetch,
  };
}

export function useUpdateProfile() {
  const queryClientInstance = useQueryClient();
  const { setUser } = useAuthStore();

  const mutation = useMutation({
    mutationFn: (data: UpdateProfileInput) => userService.updateMe(data),
    onSuccess: (user) => {
      setUser(user);
      queryClientInstance.setQueryData(queryKeys.users.me, user);
      toast.success("Profile updated successfully!");
    },
    onError: (error: ApiError) => {
      toast.error(error.message ?? "Failed to update profile.");
    },
  });

  return {
    updateProfile: mutation.mutate,
    updateProfileAsync: mutation.mutateAsync,
    isPending: mutation.isPending,
    error: mutation.error as ApiError | null,
  };
}

export function useChangePassword() {
  const mutation = useMutation({
    mutationFn: (data: ChangePasswordInput) =>
      authService.changePassword(data.currentPassword, data.newPassword),
    onSuccess: () => {
      toast.success("Password changed successfully!");
    },
    onError: (error: ApiError) => {
      toast.error(error.message ?? "Failed to change password.");
    },
  });

  return {
    changePassword: mutation.mutate,
    changePasswordAsync: mutation.mutateAsync,
    isPending: mutation.isPending,
    error: mutation.error as ApiError | null,
  };
}

export function useApiKeys() {
  const { isAuthenticated } = useAuthStore();

  const { data, isLoading, error } = useQuery({
    queryKey: queryKeys.users.apiKeys,
    queryFn: () => userService.getApiKeys(),
    enabled: isAuthenticated,
  });

  return {
    apiKeys: data ?? [],
    isLoading,
    error: error as ApiError | null,
  };
}

export function useCreateApiKey() {
  const queryClientInstance = useQueryClient();

  const mutation = useMutation({
    mutationFn: (name: string) => userService.createApiKey(name),
    onSuccess: () => {
      queryClientInstance.invalidateQueries({ queryKey: queryKeys.users.apiKeys });
    },
    onError: (error: ApiError) => {
      toast.error(error.message ?? "Failed to create API key.");
    },
  });

  return {
    createApiKey: mutation.mutate,
    createApiKeyAsync: mutation.mutateAsync,
    isPending: mutation.isPending,
    data: mutation.data,
  };
}

export function useRevokeApiKey() {
  const queryClientInstance = useQueryClient();

  const mutation = useMutation({
    mutationFn: (id: string) => userService.revokeApiKey(id),
    onSuccess: () => {
      queryClientInstance.invalidateQueries({ queryKey: queryKeys.users.apiKeys });
      toast.success("API key revoked.");
    },
    onError: (error: ApiError) => {
      toast.error(error.message ?? "Failed to revoke API key.");
    },
  });

  return {
    revokeApiKey: mutation.mutate,
    revokeApiKeyAsync: mutation.mutateAsync,
    isPending: mutation.isPending,
  };
}

export function useDeleteAccount() {
  const { logout } = useAuthStore();

  const mutation = useMutation({
    mutationFn: (password: string) => userService.deleteMe(password),
    onSuccess: () => {
      logout();
      toast.success("Account deleted. We're sorry to see you go.");
      if (typeof window !== "undefined") {
        window.location.href = "/";
      }
    },
    onError: (error: ApiError) => {
      toast.error(error.message ?? "Failed to delete account.");
    },
  });

  return {
    deleteAccount: mutation.mutate,
    deleteAccountAsync: mutation.mutateAsync,
    isPending: mutation.isPending,
  };
}
