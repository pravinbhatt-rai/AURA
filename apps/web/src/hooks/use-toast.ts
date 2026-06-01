"use client";

import { toast } from "sonner";

interface ToastOptions {
  description?: string;
  duration?: number;
  action?: {
    label: string;
    onClick: () => void;
  };
}

type ToastSecondArg = string | ToastOptions | undefined

function resolveOptions(arg: ToastSecondArg): ToastOptions {
  if (typeof arg === 'string') return { description: arg }
  return arg ?? {}
}

export function useToast() {
  return {
    success: (message: string, descriptionOrOptions?: ToastSecondArg) => {
      const opts = resolveOptions(descriptionOrOptions)
      return toast.success(message, {
        description: opts.description,
        duration: opts.duration ?? 4000,
        action: opts.action,
      })
    },

    error: (message: string, descriptionOrOptions?: ToastSecondArg) => {
      const opts = resolveOptions(descriptionOrOptions)
      return toast.error(message, {
        description: opts.description,
        duration: opts.duration ?? 6000,
        action: opts.action,
      })
    },

    warning: (message: string, options?: ToastOptions) =>
      toast.warning(message, {
        description: options?.description,
        duration: options?.duration ?? 5000,
      }),

    info: (message: string, options?: ToastOptions) =>
      toast.info(message, {
        description: options?.description,
        duration: options?.duration ?? 4000,
      }),

    loading: (message: string) => toast.loading(message),

    dismiss: (toastId?: string | number) => toast.dismiss(toastId),

    promise: <T>(
      promise: Promise<T>,
      messages: {
        loading: string;
        success: string;
        error: string;
      },
    ) =>
      toast.promise(promise, {
        loading: messages.loading,
        success: messages.success,
        error: messages.error,
      }),
  };
}
