import Link from "next/link";
import {
  Bot,
  ArrowRight,
  Play,
  GitBranch,
  BarChart3,
  Zap,

  Globe,
  Cpu,
  CheckCircle,
  Star,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

const features = [
  {
    icon: GitBranch,
    title: "Connect & Integrate",
    description:
      "Connect your repositories and data sources. Integrate with any LLM provider — OpenAI, Anthropic, Mistral, and more.",
    gradient: "from-violet-500/20 to-purple-500/20",
    iconColor: "text-violet-400",
  },
  {
    icon: BarChart3,
    title: "Analyze & Understand",
    description:
      "Deep insights into your agent behavior. Understand execution patterns, bottlenecks, and areas for improvement.",
    gradient: "from-blue-500/20 to-cyan-500/20",
    iconColor: "text-blue-400",
  },
  {
    icon: Star,
    title: "Evaluate Quality",
    description:
      "Automated evaluation pipelines. Score agent outputs against golden datasets and custom metrics.",
    gradient: "from-amber-500/20 to-yellow-500/20",
    iconColor: "text-amber-400",
  },
  {
    icon: Cpu,
    title: "Optimize Performance",
    description:
      "Fine-tune prompts and models automatically. Reduce costs while improving accuracy and response time.",
    gradient: "from-emerald-500/20 to-green-500/20",
    iconColor: "text-emerald-400",
  },
  {
    icon: Zap,
    title: "Deploy at Scale",
    description:
      "One-click deployment to any cloud. Auto-scaling, blue-green deployments, and rollbacks built in.",
    gradient: "from-rose-500/20 to-pink-500/20",
    iconColor: "text-rose-400",
  },
  {
    icon: Globe,
    title: "Monitor in Production",
    description:
      "Real-time monitoring, alerts, and observability. Know the moment something goes wrong.",
    gradient: "from-indigo-500/20 to-violet-500/20",
    iconColor: "text-indigo-400",
  },
];

const stats = [
  { value: "1,000+", label: "Agents deployed" },
  { value: "50+", label: "Teams using Aura" },
  { value: "99.9%", label: "Uptime SLA" },
  { value: "< 100ms", label: "Average latency" },
];

const benefits = [
  "No infrastructure to manage",
  "SOC2 Type II compliant",
  "Multi-cloud support",
  "Enterprise SSO",
  "99.9% uptime SLA",
  "24/7 support",
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-slate-950 text-white">
      {/* Navigation */}
      <nav className="fixed top-0 z-50 w-full border-b border-white/5 bg-slate-950/80 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          {/* Logo */}
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-violet-600 to-indigo-600 shadow-lg shadow-violet-500/30">
              <Bot className="h-4 w-4 text-white" />
            </div>
            <span className="text-lg font-bold">Aura</span>
          </div>

          {/* Nav links */}
          <div className="hidden md:flex items-center gap-6 text-sm text-slate-400">
            <a href="#features" className="hover:text-white transition-colors">
              Features
            </a>
            <a href="#stats" className="hover:text-white transition-colors">
              About
            </a>
            <a href="#pricing" className="hover:text-white transition-colors">
              Pricing
            </a>
          </div>

          {/* CTA */}
          <div className="flex items-center gap-3">
            <Button variant="ghost" size="sm" asChild className="text-slate-300 hover:text-white">
              <Link href="/login">Sign in</Link>
            </Button>
            <Button
              size="sm"
              className="bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 text-white border-0 shadow-lg shadow-violet-500/25"
              asChild
            >
              <Link href="/register">Get started free</Link>
            </Button>
          </div>
        </div>
      </nav>

      {/* Hero */}
      <section className="relative flex min-h-screen items-center justify-center overflow-hidden pt-16">
        {/* Background effects */}
        <div className="absolute inset-0">
          <div className="absolute top-1/4 left-1/2 -translate-x-1/2 -translate-y-1/2 h-[600px] w-[600px] rounded-full bg-violet-600/10 blur-3xl" />
          <div className="absolute bottom-1/4 left-1/4 h-[400px] w-[400px] rounded-full bg-indigo-600/10 blur-3xl" />
          <div className="absolute top-1/2 right-1/4 h-[300px] w-[300px] rounded-full bg-purple-600/8 blur-3xl" />
        </div>

        {/* Grid pattern */}
        <div
          className="absolute inset-0 opacity-[0.03]"
          style={{
            backgroundImage:
              "linear-gradient(rgba(255,255,255,0.5) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.5) 1px, transparent 1px)",
            backgroundSize: "60px 60px",
          }}
        />

        <div className="relative z-10 mx-auto max-w-5xl px-4 sm:px-6 lg:px-8 text-center">
          {/* Badge */}
          <div className="inline-flex items-center gap-2 rounded-full border border-violet-500/30 bg-violet-500/10 px-4 py-1.5 text-xs text-violet-300 mb-8">
            <Zap className="h-3 w-3" />
            Now in public beta — free for early adopters
          </div>

          {/* Headline */}
          <h1 className="text-5xl sm:text-6xl lg:text-7xl font-black tracking-tight leading-[1.05] mb-6">
            Build, Deploy &
            <br />
            <span className="bg-gradient-to-r from-violet-400 via-purple-400 to-indigo-400 bg-clip-text text-transparent">
              Monitor AI Agents
            </span>
          </h1>

          {/* Subtitle */}
          <p className="max-w-2xl mx-auto text-lg sm:text-xl text-slate-400 leading-relaxed mb-10">
            The professional platform for AI agent engineering teams. From prototype to
            production in minutes, not months.
          </p>

          {/* CTA buttons */}
          <div className="flex flex-col sm:flex-row gap-4 justify-center items-center mb-16">
            <Button
              size="xl"
              asChild
              className="bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 text-white border-0 shadow-xl shadow-violet-500/30 h-12 px-8 text-base"
            >
              <Link href="/register">
                Get started free
                <ArrowRight className="ml-2 h-4 w-4" />
              </Link>
            </Button>
            <Button
              size="xl"
              variant="outline"
              className="border-slate-700 text-slate-300 hover:border-slate-500 hover:text-white bg-transparent hover:bg-slate-800/50 h-12 px-8 text-base"
              asChild
            >
              <Link href="#features">
                <Play className="mr-2 h-4 w-4" />
                View demo
              </Link>
            </Button>
          </div>

          {/* Social proof */}
          <div className="flex flex-wrap items-center justify-center gap-6 text-xs text-slate-500">
            {benefits.slice(0, 3).map((benefit) => (
              <div key={benefit} className="flex items-center gap-1.5">
                <CheckCircle className="h-3.5 w-3.5 text-emerald-500" />
                {benefit}
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Stats */}
      <section id="stats" className="border-y border-white/5 bg-slate-900/50 py-16">
        <div className="mx-auto max-w-5xl px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-2 gap-8 lg:grid-cols-4">
            {stats.map((stat) => (
              <div key={stat.label} className="text-center">
                <div className="text-3xl sm:text-4xl font-black bg-gradient-to-r from-violet-400 to-indigo-400 bg-clip-text text-transparent">
                  {stat.value}
                </div>
                <div className="text-sm text-slate-400 mt-1">{stat.label}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="py-24">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          {/* Section header */}
          <div className="text-center mb-16">
            <Badge
              variant="outline"
              className="mb-4 border-violet-500/30 bg-violet-500/10 text-violet-300"
            >
              Features
            </Badge>
            <h2 className="text-3xl sm:text-4xl font-bold mb-4">
              Everything you need to ship
              <br />
              <span className="bg-gradient-to-r from-violet-400 to-indigo-400 bg-clip-text text-transparent">
                production AI agents
              </span>
            </h2>
            <p className="text-slate-400 text-lg max-w-2xl mx-auto">
              From connecting your data sources to monitoring in production — Aura covers the
              entire agent lifecycle.
            </p>
          </div>

          {/* Feature cards */}
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {features.map((feature, i) => (
              <div
                key={feature.title}
                className="group relative overflow-hidden rounded-xl border border-white/5 bg-slate-900/50 p-6 transition-all duration-300 hover:border-white/10 hover:bg-slate-800/50 hover:shadow-lg hover:shadow-violet-500/5"
                style={{ animationDelay: `${i * 100}ms` }}
              >
                <div
                  className={`absolute inset-0 bg-gradient-to-br ${feature.gradient} opacity-0 transition-opacity duration-300 group-hover:opacity-100`}
                />
                <div className="relative z-10">
                  <div
                    className={`mb-4 flex h-10 w-10 items-center justify-center rounded-lg bg-white/5 ${feature.iconColor}`}
                  >
                    <feature.icon className="h-5 w-5" />
                  </div>
                  <h3 className="mb-2 text-lg font-semibold">{feature.title}</h3>
                  <p className="text-sm text-slate-400 leading-relaxed">
                    {feature.description}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="py-24">
        <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
          <div className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-violet-900/80 via-purple-900/80 to-indigo-900/80 p-12 text-center border border-violet-500/20">
            {/* Background glow */}
            <div className="absolute inset-0 bg-gradient-to-r from-violet-600/10 to-indigo-600/10" />
            <div className="absolute top-0 left-1/2 -translate-x-1/2 h-px w-2/3 bg-gradient-to-r from-transparent via-violet-500/50 to-transparent" />

            <div className="relative z-10">
              <Badge
                variant="outline"
                className="mb-4 border-violet-400/30 bg-violet-400/10 text-violet-300"
              >
                Early access
              </Badge>
              <h2 className="text-3xl sm:text-4xl font-bold mb-4">
                Ready to build smarter agents?
              </h2>
              <p className="text-slate-300 text-lg mb-8 max-w-xl mx-auto">
                Join 50+ teams already building the future of AI with Aura. Start free, scale
                as you grow.
              </p>

              <div className="flex flex-col sm:flex-row gap-3 justify-center">
                <Button
                  size="xl"
                  asChild
                  className="bg-white text-slate-900 hover:bg-slate-100 h-12 px-8 text-base font-semibold"
                >
                  <Link href="/register">
                    Start building for free
                    <ArrowRight className="ml-2 h-4 w-4" />
                  </Link>
                </Button>
                <Button
                  size="xl"
                  variant="outline"
                  asChild
                  className="border-white/20 text-white hover:bg-white/10 h-12 px-8 text-base"
                >
                  <Link href="/login">Sign in</Link>
                </Button>
              </div>

              <p className="text-xs text-slate-400 mt-6">
                No credit card required. Free forever for small teams.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-white/5 py-12">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid gap-8 sm:grid-cols-2 lg:grid-cols-4">
            {/* Brand */}
            <div className="space-y-4">
              <div className="flex items-center gap-2">
                <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-violet-600 to-indigo-600">
                  <Bot className="h-3.5 w-3.5 text-white" />
                </div>
                <span className="font-bold">Aura</span>
              </div>
              <p className="text-sm text-slate-500">
                The AI Agent Engineering Platform for modern teams.
              </p>
            </div>

            {/* Product */}
            <div>
              <h4 className="text-sm font-semibold mb-3">Product</h4>
              <ul className="space-y-2 text-sm text-slate-500">
                <li><a href="#features" className="hover:text-slate-300 transition-colors">Features</a></li>
                <li><a href="#" className="hover:text-slate-300 transition-colors">Pricing</a></li>
                <li><a href="#" className="hover:text-slate-300 transition-colors">Changelog</a></li>
                <li><a href="#" className="hover:text-slate-300 transition-colors">Roadmap</a></li>
              </ul>
            </div>

            {/* Company */}
            <div>
              <h4 className="text-sm font-semibold mb-3">Company</h4>
              <ul className="space-y-2 text-sm text-slate-500">
                <li><a href="#" className="hover:text-slate-300 transition-colors">About</a></li>
                <li><a href="#" className="hover:text-slate-300 transition-colors">Blog</a></li>
                <li><a href="#" className="hover:text-slate-300 transition-colors">Careers</a></li>
                <li><a href="#" className="hover:text-slate-300 transition-colors">Contact</a></li>
              </ul>
            </div>

            {/* Legal */}
            <div>
              <h4 className="text-sm font-semibold mb-3">Legal</h4>
              <ul className="space-y-2 text-sm text-slate-500">
                <li><a href="#" className="hover:text-slate-300 transition-colors">Privacy</a></li>
                <li><a href="#" className="hover:text-slate-300 transition-colors">Terms</a></li>
                <li><a href="#" className="hover:text-slate-300 transition-colors">Security</a></li>
                <li><a href="#" className="hover:text-slate-300 transition-colors">Status</a></li>
              </ul>
            </div>
          </div>

          <div className="mt-12 border-t border-white/5 pt-8 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-slate-600">
            <p>&copy; {new Date().getFullYear()} Aura AI, Inc. All rights reserved.</p>
            <p>Built for teams that ship.</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
