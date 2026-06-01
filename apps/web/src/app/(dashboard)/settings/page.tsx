"use client";

import { useCurrentUser } from "@/hooks/use-user";
import { ProfileForm } from "@/features/users/components/profile-form";
import { ChangePasswordForm } from "@/features/users/components/change-password-form";
import { APIKeysList } from "@/features/users/components/api-keys-list";
import { DangerZone } from "@/features/users/components/danger-zone";
import { OllamaSettings } from "@/features/settings/ollama-settings";
import { ProfileSkeleton } from "@/components/common/ui/loading-skeleton";
import { PageHeader } from "@/components/common/ui/page-header";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Separator } from "@/components/ui/separator";

export default function SettingsPage() {
  const { user, isLoading } = useCurrentUser();

  if (isLoading || !user) {
    return (
      <div className="space-y-6">
        <PageHeader title="Settings" description="Manage your account preferences" />
        <ProfileSkeleton />
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        title="Settings"
        description="Manage your account preferences and security"
      />

      <Tabs defaultValue="general">
        <TabsList className="w-full sm:w-auto">
          <TabsTrigger value="general">General</TabsTrigger>
          <TabsTrigger value="security">Security</TabsTrigger>
          <TabsTrigger value="api-keys">API Keys</TabsTrigger>
          <TabsTrigger value="ai-models">AI Models</TabsTrigger>
          <TabsTrigger value="danger">Danger Zone</TabsTrigger>
        </TabsList>

        {/* General tab */}
        <TabsContent value="general" className="mt-6">
          <div className="max-w-xl space-y-6">
            <div>
              <h2 className="text-base font-semibold">Profile information</h2>
              <p className="text-sm text-muted-foreground mt-0.5">
                Update your name and avatar
              </p>
            </div>
            <Separator />
            <ProfileForm user={user} />
          </div>
        </TabsContent>

        {/* Security tab */}
        <TabsContent value="security" className="mt-6">
          <div className="max-w-xl space-y-6">
            <div>
              <h2 className="text-base font-semibold">Security</h2>
              <p className="text-sm text-muted-foreground mt-0.5">
                Manage your password and authentication
              </p>
            </div>
            <Separator />
            <ChangePasswordForm />
          </div>
        </TabsContent>

        {/* API Keys tab */}
        <TabsContent value="api-keys" className="mt-6">
          <div className="max-w-2xl space-y-6">
            <div>
              <h2 className="text-base font-semibold">API Keys</h2>
              <p className="text-sm text-muted-foreground mt-0.5">
                Manage API keys for programmatic access to Aura
              </p>
            </div>
            <Separator />
            <APIKeysList />
          </div>
        </TabsContent>

        {/* AI Models tab */}
        <TabsContent value="ai-models" className="mt-6">
          <div className="max-w-xl space-y-6">
            <div>
              <h2 className="text-base font-semibold">AI Models</h2>
              <p className="text-sm text-muted-foreground mt-0.5">
                Configure local model providers like Ollama
              </p>
            </div>
            <Separator />
            <OllamaSettings />
          </div>
        </TabsContent>

        {/* Danger Zone tab */}
        <TabsContent value="danger" className="mt-6">
          <div className="max-w-xl space-y-6">
            <div>
              <h2 className="text-base font-semibold">Danger Zone</h2>
              <p className="text-sm text-muted-foreground mt-0.5">
                Irreversible and destructive actions
              </p>
            </div>
            <Separator />
            <DangerZone user={user} />
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
}
