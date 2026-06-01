"use client";

import { useState } from "react";
;
import { AlertTriangle, Trash2, Loader2 } from "lucide-react";
import { useDeleteAccount } from "@/hooks/use-user";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { User } from "@/types";

interface DangerZoneProps {
  user: User;
}

export function DangerZone({ user }: DangerZoneProps) {
  const [showDialog, setShowDialog] = useState(false);
  const [confirmText, setConfirmText] = useState("");
  const [password, setPassword] = useState("");
  const { deleteAccount, isPending } = useDeleteAccount();

  const confirmPhrase = `delete ${user.email}`;
  const canDelete =
    confirmText.toLowerCase() === confirmPhrase.toLowerCase() && password.length >= 1;

  const handleDelete = () => {
    if (!canDelete) return;
    deleteAccount(password);
  };

  return (
    <>
      <div className="rounded-lg border border-destructive/40 bg-destructive/5 p-5">
        <div className="flex items-start gap-3">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-destructive/15">
            <AlertTriangle className="h-4 w-4 text-destructive" />
          </div>
          <div className="min-w-0 flex-1">
            <h3 className="text-sm font-semibold text-destructive">Delete account</h3>
            <p className="text-sm text-muted-foreground mt-1">
              Permanently delete your Aura account and all associated data. This action cannot
              be undone.
            </p>
            <Button
              variant="destructive"
              size="sm"
              className="mt-4"
              onClick={() => setShowDialog(true)}
            >
              <Trash2 className="h-3.5 w-3.5 mr-1.5" />
              Delete account
            </Button>
          </div>
        </div>
      </div>

      <Dialog
        open={showDialog}
        onOpenChange={(open) => {
          if (!open) {
            setConfirmText("");
            setPassword("");
          }
          setShowDialog(open);
        }}
      >
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-full bg-red-100 dark:bg-red-900/30">
                <AlertTriangle className="h-5 w-5 text-red-600 dark:text-red-400" />
              </div>
              <div>
                <DialogTitle>Delete your account?</DialogTitle>
              </div>
            </div>
          </DialogHeader>

          <div className="space-y-4 py-2">
            <div className="space-y-2 text-sm text-muted-foreground">
              <DialogDescription>This will permanently delete:</DialogDescription>
              <ul className="list-disc list-inside space-y-1 text-xs">
                <li>Your account and profile</li>
                <li>All projects you own</li>
                <li>All API keys</li>
                <li>All associated data</li>
              </ul>
              <p className="font-medium text-foreground text-sm">This action cannot be undone.</p>
            </div>

            <div className="space-y-2">
              <Label htmlFor="confirmText" className="text-xs">
                Type{" "}
                <code className="bg-muted px-1 py-0.5 rounded text-foreground font-mono">
                  {confirmPhrase}
                </code>{" "}
                to confirm
              </Label>
              <Input
                id="confirmText"
                value={confirmText}
                onChange={(e) => setConfirmText(e.target.value)}
                placeholder={confirmPhrase}
                disabled={isPending}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="deletePassword" className="text-xs">
                Enter your password
              </Label>
              <Input
                id="deletePassword"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Your current password"
                disabled={isPending}
              />
            </div>
          </div>

          <DialogFooter>
            <Button
              variant="outline"
              onClick={() => setShowDialog(false)}
              disabled={isPending}
            >
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={handleDelete}
              disabled={!canDelete || isPending}
            >
              {isPending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Deleting...
                </>
              ) : (
                "Delete account"
              )}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
