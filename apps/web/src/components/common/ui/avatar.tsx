import { cn, getInitials, generateAvatarColor } from "@/lib/utils";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";

interface UserAvatarProps {
  firstName?: string;
  lastName?: string;
  avatarUrl?: string | null;
  size?: "xs" | "sm" | "md" | "lg" | "xl";
  showOnline?: boolean;
  className?: string;
}

const sizeClasses = {
  xs: "h-6 w-6 text-[10px]",
  sm: "h-8 w-8 text-xs",
  md: "h-10 w-10 text-sm",
  lg: "h-12 w-12 text-base",
  xl: "h-16 w-16 text-lg",
};

const onlineSizeClasses = {
  xs: "h-1.5 w-1.5 right-0 bottom-0",
  sm: "h-2 w-2 right-0 bottom-0",
  md: "h-2.5 w-2.5 right-0 bottom-0",
  lg: "h-3 w-3 right-0.5 bottom-0.5",
  xl: "h-3.5 w-3.5 right-1 bottom-1",
};

export function UserAvatar({
  firstName,
  lastName,
  avatarUrl,
  size = "md",
  showOnline = false,
  className,
}: UserAvatarProps) {
  const initials = getInitials(firstName, lastName);
  const colorClass = generateAvatarColor(`${firstName}${lastName}`);

  return (
    <div className={cn("relative inline-flex", className)}>
      <Avatar className={cn(sizeClasses[size])}>
        {avatarUrl && <AvatarImage src={avatarUrl} alt={[firstName, lastName].filter(Boolean).join(' ') || 'User'} />}
        <AvatarFallback className={cn(colorClass, "text-white font-medium")}>
          {initials}
        </AvatarFallback>
      </Avatar>
      {showOnline && (
        <span
          className={cn(
            "absolute rounded-full bg-emerald-500 ring-2 ring-background",
            onlineSizeClasses[size],
          )}
        />
      )}
    </div>
  );
}
