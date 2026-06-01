"use client";

import { useState } from "react";
import { useForm } from "react-hook-form";
import { useApiKeys, useCreateApiKey, useRevokeApiKey } from "@/hooks/use-user";
import { formatDate, formatRelativeTime } from "@/lib/utils";
import { ConfirmDialog } from "@/components/common/ui/confirm-dialog";
import { TableSkeleton } from "@/components/common/ui/loading-skeleton";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Key, Plus, Trash2, Copy, Check, AlertTriangle, Loader2 } from "lucide-react";
import type { APIKey } from "@/types";
import { toast } from "sonner";

interface CreateKeyDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

function CreateKeyDialog({ open, onOpenChange }: CreateKeyDialogProps) {
  const [newKey, setNewKey] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const { createApiKeyAsync, isPending } = useCreateApiKey();
  const { register, handleSubmit, reset, formState: { errors } } = useForm<{ name: string }>();

  const onSubmit = async (data: { name: string }) => {
    try {
      const result = await createApiKeyAsync(data.name);
      setNewKey(result.key);
    } catch {
      // Error handled in hook
    }
  };

  const handleCopy = async () => {
    if (!newKey) return;
    await navigator.clipboard.writeText(newKey);
    setCopied(true);
    toast.success("API key copied to clipboard");
    setTimeout(() => setCopied(false), 2000);
  };

  const handleClose = () => {
    setNewKey(null);
    reset();
    onOpenChange(false);
  };

  return (
    <Dialog open={open} onOpenChange={handleClose}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{newKey ? "API Key Created" : "Create API Key"}</DialogTitle>
          <DialogDescription>
            {newKey
              ? "Copy your API key now. You won't be able to see it again."
              : "Give your API key a descriptive name."}
          </DialogDescription>
        </DialogHeader>

        {newKey ? (
          <div className="space-y-4">
            <div className="flex items-center gap-2 rounded-lg border bg-muted/50 p-3">
              <AlertTriangle className="h-4 w-4 shrink-0 text-amber-500" />
              <p className="text-xs text-muted-foreground">
                Store this key securely — it will only be shown once.
              </p>
            </div>
            <div className="flex gap-2">
              <Input
                value={newKey}
                readOnly
                className="font-mono text-xs"
              />
              <Button variant="outline" size="icon" onClick={handleCopy}>
                {copied ? <Check className="h-4 w-4 text-emerald-500" /> : <Copy className="h-4 w-4" />}
              </Button>
            </div>
            <DialogFooter>
              <Button onClick={handleClose} className="w-full">
                Done
              </Button>
            </DialogFooter>
          </div>
        ) : (
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="keyName">Key name</Label>
              <Input
                id="keyName"
                placeholder="e.g., Production API, CI/CD"
                autoFocus
                disabled={isPending}
                {...register("name", { required: "Key name is required" })}
              />
              {errors.name && (
                <p className="text-xs text-destructive">{errors.name.message}</p>
              )}
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={handleClose} disabled={isPending}>
                Cancel
              </Button>
              <Button type="submit" disabled={isPending}>
                {isPending ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Creating...
                  </>
                ) : (
                  "Create key"
                )}
              </Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}

export function APIKeysList() {
  const [showCreateDialog, setShowCreateDialog] = useState(false);
  const [keyToRevoke, setKeyToRevoke] = useState<APIKey | null>(null);

  const { apiKeys, isLoading } = useApiKeys();
  const { revokeApiKey, isPending: isRevoking } = useRevokeApiKey();

  if (isLoading) {
    return <TableSkeleton rows={2} cols={3} />;
  }

  return (
    <>
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-sm font-medium">API keys</h3>
            <p className="text-xs text-muted-foreground mt-0.5">
              Use these keys to authenticate API requests
            </p>
          </div>
          <Button size="sm" onClick={() => setShowCreateDialog(true)}>
            <Plus className="h-3.5 w-3.5 mr-1.5" />
            Create key
          </Button>
        </div>

        {apiKeys.length === 0 ? (
          <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border p-8 text-center">
            <Key className="h-8 w-8 text-muted-foreground mb-3" />
            <p className="text-sm font-medium">No API keys yet</p>
            <p className="text-xs text-muted-foreground mt-1">
              Create an API key to authenticate programmatic access
            </p>
          </div>
        ) : (
          <div className="divide-y divide-border rounded-lg border">
            {apiKeys.map((key) => (
              <div key={key.id} className="flex items-center gap-3 p-4">
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-muted">
                  <Key className="h-4 w-4 text-muted-foreground" />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <p className="text-sm font-medium truncate">{key.name}</p>
                    <code className="text-xs bg-muted px-1.5 py-0.5 rounded font-mono text-muted-foreground">
                      {key.prefix}...
                    </code>
                  </div>
                  <div className="flex items-center gap-3 mt-0.5">
                    <span className="text-xs text-muted-foreground">
                      Created {formatDate(key.createdAt)}
                    </span>
                    {key.lastUsedAt && (
                      <span className="text-xs text-muted-foreground">
                        Last used {formatRelativeTime(key.lastUsedAt)}
                      </span>
                    )}
                    {!key.lastUsedAt && (
                      <Badge variant="outline" className="text-xs">
                        Never used
                      </Badge>
                    )}
                  </div>
                </div>
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-7 w-7 text-muted-foreground hover:text-destructive"
                  onClick={() => setKeyToRevoke(key)}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  <span className="sr-only">Revoke key</span>
                </Button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Create dialog */}
      <CreateKeyDialog
        open={showCreateDialog}
        onOpenChange={setShowCreateDialog}
      />

      {/* Revoke confirm */}
      <ConfirmDialog
        open={Boolean(keyToRevoke)}
        onOpenChange={(open) => !open && setKeyToRevoke(null)}
        title="Revoke API key"
        description={`Revoke "${keyToRevoke?.name}"? Any applications using this key will lose access immediately.`}
        confirmLabel="Revoke key"
        variant="destructive"
        isLoading={isRevoking}
        onConfirm={() => {
          if (keyToRevoke) {
            revokeApiKey(keyToRevoke.id);
            setKeyToRevoke(null);
          }
        }}
      />
    </>
  );
}
