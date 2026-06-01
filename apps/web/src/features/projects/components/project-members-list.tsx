"use client";

import { useState } from "react";
import { useProjectMembers, useRemoveMember, useUpdateMemberRole } from "@/hooks/use-projects";
import { useAuthStore } from "@/store/auth.store";
import { UserAvatar } from "@/components/common/ui/avatar";
import { ConfirmDialog } from "@/components/common/ui/confirm-dialog";
import { InviteMemberDialog } from "./invite-member-dialog";
import { TableSkeleton } from "@/components/common/ui/loading-skeleton";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { UserPlus, Trash2 } from "lucide-react";
import type { ProjectMember, ProjectRole } from "@/types";
import { cn } from "@/lib/utils";

interface ProjectMembersListProps {
  projectId: string;
  currentUserRole?: ProjectRole;
}

const roleBadgeVariants: Record<ProjectRole, string> = {
  owner: "bg-violet-100 text-violet-800 dark:bg-violet-900/30 dark:text-violet-400",
  admin: "bg-blue-100 text-blue-800 dark:bg-blue-900/30 dark:text-blue-400",
  member: "bg-slate-100 text-slate-800 dark:bg-slate-800 dark:text-slate-300",
  viewer: "bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-400",
};

const changeableRoles = ["admin", "member", "viewer"] as const;

export function ProjectMembersList({ projectId, currentUserRole }: ProjectMembersListProps) {
  const [showInviteDialog, setShowInviteDialog] = useState(false);
  const [memberToRemove, setMemberToRemove] = useState<ProjectMember | null>(null);

  const { members, isLoading } = useProjectMembers(projectId);
  const { removeMember, isPending: isRemoving } = useRemoveMember(projectId);
  const { updateMemberRole } = useUpdateMemberRole(projectId);
  const { user } = useAuthStore();

  const canManage = currentUserRole === "owner" || currentUserRole === "admin";

  if (isLoading) {
    return <TableSkeleton rows={3} cols={3} />;
  }

  return (
    <>
      <div className="space-y-4">
        {/* Header */}
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-sm font-medium">Team members</h3>
            <p className="text-xs text-muted-foreground mt-0.5">
              {members.length} {members.length === 1 ? "member" : "members"}
            </p>
          </div>
          {canManage && (
            <Button size="sm" onClick={() => setShowInviteDialog(true)}>
              <UserPlus className="h-3.5 w-3.5 mr-1.5" />
              Invite member
            </Button>
          )}
        </div>

        {/* Members list */}
        <div className="divide-y divide-border rounded-lg border">
          {members.map((member) => (
            <div
              key={member.id}
              className="flex items-center gap-3 p-4"
            >
              <UserAvatar
                firstName={member.user?.firstName}
                lastName={member.user?.lastName}
                avatarUrl={member.user?.avatarUrl}
                size="sm"
              />
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <p className="text-sm font-medium truncate">
                    {member.user?.firstName} {member.user?.lastName}
                    {member.user?.id === user?.id && (
                      <span className="text-muted-foreground font-normal"> (you)</span>
                    )}
                  </p>
                </div>
                <p className="text-xs text-muted-foreground truncate">{member.user?.email}</p>
              </div>

              {/* Role */}
              <div className="flex items-center gap-2">
                {canManage && member.role !== "owner" && member.user?.id !== user?.id ? (
                  <Select
                    defaultValue={member.role}
                    onValueChange={(value) =>
                      updateMemberRole({ userId: member.userId, role: value })
                    }
                  >
                    <SelectTrigger className="h-7 w-28 text-xs">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {changeableRoles.map((role) => (
                        <SelectItem key={role} value={role} className="text-xs capitalize">
                          {role}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                ) : (
                  <Badge
                    variant="outline"
                    className={cn(
                      "capitalize text-xs font-medium",
                      roleBadgeVariants[member.role],
                    )}
                  >
                    {member.role}
                  </Badge>
                )}

                {canManage && member.role !== "owner" && member.user?.id !== user?.id && (
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-7 w-7 text-muted-foreground hover:text-destructive"
                    onClick={() => setMemberToRemove(member)}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    <span className="sr-only">Remove member</span>
                  </Button>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Remove confirm */}
      <ConfirmDialog
        open={Boolean(memberToRemove)}
        onOpenChange={(open) => !open && setMemberToRemove(null)}
        title="Remove member"
        description={`Remove ${memberToRemove?.user?.firstName ?? 'this member'} ${memberToRemove?.user?.lastName ?? ''} from this project? They will lose access immediately.`}
        confirmLabel="Remove"
        variant="destructive"
        isLoading={isRemoving}
        onConfirm={() => {
          if (memberToRemove) {
            removeMember(memberToRemove.userId);
            setMemberToRemove(null);
          }
        }}
      />

      {/* Invite dialog */}
      <InviteMemberDialog
        projectId={projectId}
        open={showInviteDialog}
        onOpenChange={setShowInviteDialog}
      />
    </>
  );
}
