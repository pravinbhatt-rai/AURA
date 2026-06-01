"use client";

import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2, Save } from "lucide-react";
import { useUpdateProfile } from "@/hooks/use-user";
import { updateProfileSchema, type UpdateProfileInput } from "@/lib/validations";
import { UserAvatar } from "@/components/common/ui/avatar";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { cn } from "@/lib/utils";
import type { User } from "@/types";

interface ProfileFormProps {
  user: User;
}

export function ProfileForm({ user }: ProfileFormProps) {
  const { updateProfile, isPending } = useUpdateProfile();

  const {
    register,
    handleSubmit,
    watch,
    reset,
    formState: { errors, isDirty },
  } = useForm<UpdateProfileInput>({
    resolver: zodResolver(updateProfileSchema),
    defaultValues: {
      firstName: user.firstName,
      lastName: user.lastName,
      avatarUrl: user.avatarUrl ?? "",
    },
  });

  useEffect(() => {
    reset({
      firstName: user.firstName,
      lastName: user.lastName,
      avatarUrl: user.avatarUrl ?? "",
    });
  }, [user, reset]);

  const watchedFirstName = watch("firstName") || user.firstName;
  const watchedLastName = watch("lastName") || user.lastName;
  const watchedAvatarUrl = watch("avatarUrl");

  const onSubmit = (data: UpdateProfileInput) => {
    updateProfile({
      firstName: data.firstName,
      lastName: data.lastName,
      avatarUrl: data.avatarUrl || undefined,
    });
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
      {/* Avatar preview */}
      <div className="flex items-center gap-4">
        <UserAvatar
          firstName={watchedFirstName}
          lastName={watchedLastName}
          avatarUrl={watchedAvatarUrl || undefined}
          size="xl"
        />
        <div>
          <p className="text-sm font-medium">
            {watchedFirstName} {watchedLastName}
          </p>
          <p className="text-xs text-muted-foreground">{user.email}</p>
        </div>
      </div>

      {/* Name fields */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="firstName">First name</Label>
          <Input
            id="firstName"
            placeholder="Jane"
            disabled={isPending}
            className={cn(errors.firstName && "border-destructive")}
            {...register("firstName")}
          />
          {errors.firstName && (
            <p className="text-xs text-destructive">{errors.firstName.message}</p>
          )}
        </div>
        <div className="space-y-2">
          <Label htmlFor="lastName">Last name</Label>
          <Input
            id="lastName"
            placeholder="Doe"
            disabled={isPending}
            className={cn(errors.lastName && "border-destructive")}
            {...register("lastName")}
          />
          {errors.lastName && (
            <p className="text-xs text-destructive">{errors.lastName.message}</p>
          )}
        </div>
      </div>

      {/* Email (read-only) */}
      <div className="space-y-2">
        <Label htmlFor="email">Email address</Label>
        <Input
          id="email"
          type="email"
          value={user.email}
          disabled
          className="bg-muted/50 text-muted-foreground"
          readOnly
        />
        <p className="text-xs text-muted-foreground">
          Email address cannot be changed. Contact support if needed.
        </p>
      </div>

      {/* Avatar URL */}
      <div className="space-y-2">
        <Label htmlFor="avatarUrl">Avatar URL <span className="text-xs text-muted-foreground">(optional)</span></Label>
        <Input
          id="avatarUrl"
          type="url"
          placeholder="https://example.com/avatar.jpg"
          disabled={isPending}
          className={cn(errors.avatarUrl && "border-destructive")}
          {...register("avatarUrl")}
        />
        {errors.avatarUrl && (
          <p className="text-xs text-destructive">{errors.avatarUrl.message}</p>
        )}
      </div>

      <Button type="submit" disabled={isPending || !isDirty}>
        {isPending ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" />
            Saving...
          </>
        ) : (
          <>
            <Save className="h-4 w-4" />
            Save changes
          </>
        )}
      </Button>
    </form>
  );
}
