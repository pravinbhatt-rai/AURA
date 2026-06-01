"use client";

import Link from "next/link";
import { useCurrentUser } from "@/hooks/use-user";
import { useProjects } from "@/hooks/use-projects";
import { useAuthStore } from "@/store/auth.store";
import { UserAvatar } from "@/components/common/ui/avatar";
import { ProfileSkeleton } from "@/components/common/ui/loading-skeleton";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { formatDate, formatRelativeTime } from "@/lib/utils";
import {
  Mail,
  Calendar,
  FolderOpen,
  CheckCircle2,
  Clock,
  Settings,
  Shield,
} from "lucide-react";

export default function ProfilePage() {
  const { user, isLoading } = useCurrentUser();
  const { user: storeUser } = useAuthStore();
  const { projects, isLoading: isLoadingProjects } = useProjects({ limit: 5 });

  const displayUser = user ?? storeUser;

  if (isLoading || !displayUser) {
    return <ProfileSkeleton />;
  }

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Profile header card */}
      <Card>
        <CardContent className="p-6">
          <div className="flex flex-col sm:flex-row items-start sm:items-center gap-6">
            {/* Avatar */}
            <UserAvatar
              firstName={displayUser.firstName}
              lastName={displayUser.lastName}
              avatarUrl={displayUser.avatarUrl}
              size="xl"
              showOnline
            />

            {/* Info */}
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-3 flex-wrap">
                <h1 className="text-2xl font-bold">
                  {displayUser.firstName} {displayUser.lastName}
                </h1>
                {displayUser.isEmailVerified ? (
                  <Badge
                    variant="outline"
                    className="gap-1 text-emerald-600 border-emerald-200 bg-emerald-50 dark:border-emerald-800 dark:bg-emerald-900/20 dark:text-emerald-400"
                  >
                    <CheckCircle2 className="h-3 w-3" />
                    Verified
                  </Badge>
                ) : (
                  <Badge
                    variant="outline"
                    className="gap-1 text-amber-600 border-amber-200 bg-amber-50 dark:border-amber-800 dark:bg-amber-900/20 dark:text-amber-400"
                  >
                    <Clock className="h-3 w-3" />
                    Unverified
                  </Badge>
                )}
              </div>

              <div className="flex flex-wrap gap-4 mt-3">
                <div className="flex items-center gap-1.5 text-sm text-muted-foreground">
                  <Mail className="h-3.5 w-3.5" />
                  {displayUser.email}
                </div>
                <div className="flex items-center gap-1.5 text-sm text-muted-foreground">
                  <Calendar className="h-3.5 w-3.5" />
                  Joined {formatDate(displayUser.createdAt)}
                </div>
                <div className="flex items-center gap-1.5 text-sm text-muted-foreground">
                  <FolderOpen className="h-3.5 w-3.5" />
                  {isLoadingProjects ? "..." : projects.length} projects
                </div>
              </div>
            </div>

            {/* Actions */}
            <Button variant="outline" size="sm" asChild>
              <Link href="/settings">
                <Settings className="h-3.5 w-3.5 mr-1.5" />
                Edit profile
              </Link>
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Grid */}
      <div className="grid gap-6 lg:grid-cols-3">
        {/* Recent projects */}
        <div className="lg:col-span-2">
          <Card>
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between">
                <CardTitle className="text-base">Recent projects</CardTitle>
                <Button variant="ghost" size="sm" asChild>
                  <Link href="/projects">View all</Link>
                </Button>
              </div>
            </CardHeader>
            <CardContent>
              {isLoadingProjects ? (
                <div className="space-y-3">
                  {[1, 2, 3].map((i) => (
                    <div key={i} className="h-10 rounded animate-pulse bg-muted" />
                  ))}
                </div>
              ) : projects.length > 0 ? (
                <div className="divide-y divide-border">
                  {projects.map((project) => (
                    <Link
                      key={project.id}
                      href={`/projects/${project.id}`}
                      className="flex items-center justify-between py-3 group"
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <div className="flex h-8 w-8 items-center justify-center rounded-md bg-primary/10 group-hover:bg-primary/20 transition-colors">
                          <FolderOpen className="h-4 w-4 text-primary" />
                        </div>
                        <div className="min-w-0">
                          <p className="text-sm font-medium truncate group-hover:text-primary transition-colors">
                            {project.name}
                          </p>
                          <p className="text-xs text-muted-foreground">
                            Updated {formatRelativeTime(project.updatedAt)}
                          </p>
                        </div>
                      </div>
                      <Badge
                        variant="outline"
                        className={
                          project.status === "active"
                            ? "text-emerald-600 border-emerald-200 dark:text-emerald-400"
                            : "text-muted-foreground"
                        }
                      >
                        {project.status}
                      </Badge>
                    </Link>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-muted-foreground text-center py-4">
                  No projects yet.{" "}
                  <Link href="/projects" className="text-primary hover:underline">
                    Create one
                  </Link>
                </p>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Account info */}
        <div>
          <Card>
            <CardHeader className="pb-3">
              <div className="flex items-center gap-2">
                <Shield className="h-4 w-4 text-muted-foreground" />
                <CardTitle className="text-base">Account details</CardTitle>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div>
                <p className="text-xs text-muted-foreground">User ID</p>
                <p className="text-xs font-mono text-foreground mt-0.5 truncate">
                  {displayUser.id}
                </p>
              </div>
              <Separator />
              <div>
                <p className="text-xs text-muted-foreground">Member since</p>
                <p className="text-sm mt-0.5">{formatDate(displayUser.createdAt, "MMMM d, yyyy")}</p>
              </div>
              <Separator />
              <div>
                <p className="text-xs text-muted-foreground">Last updated</p>
                <p className="text-sm mt-0.5">{formatRelativeTime(displayUser.updatedAt)}</p>
              </div>
              <Separator />
              <div>
                <p className="text-xs text-muted-foreground">Email status</p>
                <div className="flex items-center gap-1.5 mt-0.5">
                  {displayUser.isEmailVerified ? (
                    <>
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                      <span className="text-sm text-emerald-600 dark:text-emerald-400">Verified</span>
                    </>
                  ) : (
                    <>
                      <Clock className="h-3.5 w-3.5 text-amber-500" />
                      <span className="text-sm text-amber-600 dark:text-amber-400">Pending verification</span>
                    </>
                  )}
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
