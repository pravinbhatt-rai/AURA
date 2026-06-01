"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import { useUIStore } from "@/store/ui.store";
import { useAuth } from "@/hooks/use-auth";
import { UserAvatar } from "@/components/common/ui/avatar";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import { Cpu, Wand2,
  LayoutDashboard,
  FolderOpen,
  Rocket,
  Activity,
  Settings,
  LogOut,
  ChevronLeft,
  ChevronRight,
  Bot,
  Sparkles,
  BarChart3,
  Network,
  Blocks,
  Brain,
  GitBranch as Github,
  GitMerge,
  ShoppingCart,
  Users,
  Building2,
  Terminal,
  TrendingUp,
  Globe,
  Key,
  Shield,
  CheckCircle2,
  Wrench,
} from "lucide-react";

interface NavItem {
  label: string;
  href: string;
  icon: React.ElementType;
  comingSoon?: boolean;
  highlight?: boolean;
}

const navItems: NavItem[] = [
  { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard },
  { label: "Projects", href: "/projects", icon: FolderOpen },
  { label: "Copilot", href: "/copilot", icon: Sparkles, highlight: true },
  { label: "Architect", href: "/architect", icon: Wand2 },
  { label: "Importer", href: "/importer", icon: Github },
  { label: "Composer", href: "/composer", icon: GitMerge },
  { label: "Marketplace", href: "/marketplace", icon: ShoppingCart },
  { label: "Swarm", href: "/swarm", icon: Users },
  { label: "Enterprise", href: "/enterprise", icon: Building2 },
  { label: "Aura OS", href: "/os", icon: Terminal, highlight: true },
  { label: "Evolution", href: "/evolution", icon: TrendingUp },
  { label: "Fabric", href: "/fabric", icon: Globe },
  { label: "Sandbox", href: "/sandbox", icon: Shield },
  { label: "Permissions", href: "/permissions", icon: Key },
  { label: "Approvals", href: "/approvals", icon: CheckCircle2 },
  { label: "Deployments", href: "/deployments", icon: Rocket },
  { label: "Sandboxes", href: "/sandboxes", icon: Shield },
  { label: "Network", href: "/network", icon: Network },
  { label: "Endpoints", href: "/endpoints", icon: Globe },
  { label: "Runtime", href: "/runtime", icon: Cpu },
  { label: "Memory", href: "/agent-memory", icon: Brain },
  { label: "Tools", href: "/tool-runtime", icon: Wrench },
  { label: "Gateway", href: "/gateway", icon: Globe },
  { label: "Launch", href: "/launch", icon: Rocket, highlight: true },
  { label: "Studio", href: "/studio", icon: Blocks },
  { label: "Platform", href: "/platform", icon: Cpu },
  { label: "Graph", href: "/graph", icon: Network },
  { label: "Observability", href: "/observability", icon: BarChart3 },
  { label: "Monitoring", href: "/monitoring", icon: Activity, comingSoon: true },
];

const bottomNavItems: NavItem[] = [
  { label: "Settings", href: "/settings", icon: Settings },
];

interface SidebarNavItemProps {
  item: NavItem;
  collapsed: boolean;
  isActive: boolean;
}

function SidebarNavItem({ item, collapsed, isActive }: SidebarNavItemProps) {
  const Icon = item.icon;

  const content = (
    <Link
      href={item.comingSoon ? "#" : item.href}
      className={cn(
        "group flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-all duration-200",
        isActive
          ? "bg-primary text-primary-foreground shadow-sm"
          : item.highlight && !isActive
            ? "text-violet-400 hover:bg-violet-500/10 hover:text-violet-300"
            : "text-sidebar-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground",
        item.comingSoon && "cursor-not-allowed opacity-50",
        collapsed && "justify-center px-2",
      )}
      onClick={(e) => item.comingSoon && e.preventDefault()}
    >
      <Icon
        className={cn("shrink-0", collapsed ? "h-5 w-5" : "h-4 w-4")}
        aria-hidden="true"
      />
      {!collapsed && (
        <span className="flex-1 truncate">{item.label}</span>
      )}
      {!collapsed && item.comingSoon && (
        <span className="ml-auto rounded-full bg-muted px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground">
          Soon
        </span>
      )}
    </Link>
  );

  if (collapsed) {
    return (
      <Tooltip>
        <TooltipTrigger asChild>{content}</TooltipTrigger>
        <TooltipContent side="right" className="flex items-center gap-2">
          {item.label}
          {item.comingSoon && (
            <span className="text-xs text-muted-foreground">(Coming soon)</span>
          )}
        </TooltipContent>
      </Tooltip>
    );
  }

  return content;
}

export function AppSidebar() {
  const pathname = usePathname();
  const { sidebarCollapsed, setSidebarCollapsed } = useUIStore();
  const { user, logout } = useAuth();

  const isActive = (href: string) => {
    if (href === "/dashboard") return pathname === "/dashboard";
    return pathname.startsWith(href);
  };

  return (
    <TooltipProvider delayDuration={0}>
      <aside
        className={cn(
          "relative flex h-full flex-col bg-sidebar border-r border-sidebar-border transition-all duration-300 ease-in-out",
          sidebarCollapsed ? "w-[60px]" : "w-[240px]",
        )}
      >
        {/* Logo */}
        <div
          className={cn(
            "flex h-16 items-center border-b border-sidebar-border px-3",
            sidebarCollapsed ? "justify-center" : "gap-3 px-4",
          )}
        >
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-violet-600 to-indigo-600 shadow-lg shadow-violet-500/30">
            <Bot className="h-4 w-4 text-white" />
          </div>
          {!sidebarCollapsed && (
            <div>
              <span className="text-lg font-bold tracking-tight gradient-text">Aura</span>
              <p className="text-[10px] text-muted-foreground leading-none mt-0.5">
                AI Agent Platform
              </p>
            </div>
          )}
        </div>

        {/* Navigation */}
        <ScrollArea className="flex-1 px-2 py-4">
          <nav className="space-y-1">
            {navItems.map((item) => (
              <SidebarNavItem
                key={item.href}
                item={item}
                collapsed={sidebarCollapsed}
                isActive={isActive(item.href)}
              />
            ))}
          </nav>
        </ScrollArea>

        {/* Bottom section */}
        <div className="border-t border-sidebar-border p-2 space-y-1">
          {bottomNavItems.map((item) => (
            <SidebarNavItem
              key={item.href}
              item={item}
              collapsed={sidebarCollapsed}
              isActive={isActive(item.href)}
            />
          ))}

          {/* User section */}
          {user && (
            <div
              className={cn(
                "flex items-center gap-3 rounded-lg px-3 py-2.5",
                sidebarCollapsed && "justify-center px-2",
              )}
            >
              <Link href="/profile">
                <UserAvatar
                  firstName={user.firstName}
                  lastName={user.lastName}
                  avatarUrl={user.avatarUrl}
                  size="sm"
                  className="cursor-pointer hover:ring-2 hover:ring-primary transition-all"
                />
              </Link>
              {!sidebarCollapsed && (
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium leading-none">
                    {user.firstName} {user.lastName}
                  </p>
                  <p className="truncate text-xs text-muted-foreground mt-0.5">
                    {user.email}
                  </p>
                </div>
              )}
              {!sidebarCollapsed && (
                <Tooltip>
                  <TooltipTrigger asChild>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-7 w-7 shrink-0 text-muted-foreground hover:text-foreground"
                      onClick={() => logout()}
                    >
                      <LogOut className="h-3.5 w-3.5" />
                      <span className="sr-only">Sign out</span>
                    </Button>
                  </TooltipTrigger>
                  <TooltipContent side="right">Sign out</TooltipContent>
                </Tooltip>
              )}
            </div>
          )}
        </div>

        {/* Collapse toggle */}
        <button
          onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
          className={cn(
            "absolute -right-3 top-[72px] flex h-6 w-6 items-center justify-center rounded-full border border-sidebar-border bg-background shadow-sm transition-all hover:bg-accent z-10",
          )}
          aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {sidebarCollapsed ? (
            <ChevronRight className="h-3 w-3" />
          ) : (
            <ChevronLeft className="h-3 w-3" />
          )}
        </button>
      </aside>
    </TooltipProvider>
  );
}
