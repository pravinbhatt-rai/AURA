import { apiClient } from "@/lib/axios";
import type { User, APIKey, CreateAPIKeyResponse } from "@/types";
import type { UpdateProfileInput } from "@/lib/validations";

export const userService = {
  async getMe(): Promise<User> {
    const response = await apiClient.get<User>("/users/me");
    return response.data;
  },

  async updateMe(data: UpdateProfileInput): Promise<User> {
    const response = await apiClient.patch<User>("/users/me", data);
    return response.data;
  },

  async deleteMe(password: string): Promise<void> {
    await apiClient.delete("/users/me", { data: { password } });
  },

  async getApiKeys(): Promise<APIKey[]> {
    const response = await apiClient.get<APIKey[]>("/users/me/api-keys");
    return response.data;
  },

  async createApiKey(name: string): Promise<CreateAPIKeyResponse> {
    const response = await apiClient.post<CreateAPIKeyResponse>("/users/me/api-keys", { name });
    return response.data;
  },

  async revokeApiKey(id: string): Promise<void> {
    await apiClient.delete(`/users/me/api-keys/${id}`);
  },
};
