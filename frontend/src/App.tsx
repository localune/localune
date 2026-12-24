import { useVideoScreenAwake } from "./lib/screen-awake";
import Workflows from "./pages/Workflows";
import "./navigation.css";
import SitePreview from "./pages/SitePreview";
import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  NavLink,
  Route,
  Routes,
  useLocation,
  useNavigate,
} from "react-router-dom";
import { Command } from "cmdk";
import * as Dialog from "@radix-ui/react-dialog";
import {
  Activity,
  History,
  Workflow,
  AudioLines,
  Bot,
  Box,
  Code2,
  Camera,
  ScanFace,
  Speech,
  Command as CommandIcon,
  Film,
  FolderGit2,
  LayoutDashboard,
  Image,
  Images,
  Layers,
  LogOut,
  PanelLeft,
  MessageSquare,
  Search,
  Settings2,
  Sparkles,
  Terminal,
  Users,
  X,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { api, useHardware } from "./api";
import { Empty, PageTitle } from "./components/common";
import { Button } from "./components/ui/button";
import { Memory, MemoryDetail } from "./pages/Memory";
import { Models, ModelDetail } from "./pages/Models";
import ModelSetup from "./pages/ModelSetup";
import ModelDiscover from "./pages/ModelDiscover";
import { Agents, AgentDetail } from "./pages/Agents";
import Coding from "./pages/Coding";
import CodingSession from "./pages/CodingSessions";
import AdvancedWorkspaces from "./components/AdvancedWorkspaces";
import Chat from "./pages/Chat";
import Audio from "./pages/Audio";
import Avatars from "./pages/Avatars";
import VideoSwap from "./pages/VideoSwap";
import Live from "./pages/Live";
import Talk from "./pages/Talk";
import Video from "./pages/Video";
import Dashboard from "./pages/Dashboard";
import { RunDetail, Runs } from "./pages/Runs";
import ImagesWorkspace from "./pages/Images";
import CreativeWorkspace from "./components/creative/CreativeWorkspace";
import { Library, ArtifactDetail } from "./pages/Library";
import { SystemRoute, SystemDiagnostics } from "./pages/System";
import Settings from "./pages/Settings";
import { Projects, NewProject, ProjectDetail } from "./pages/Projects";
import type { OperatorStatus } from "./pages/OperatorLogin";
import { useAccount } from "./account-context";
import { clearPrivateBrowserState } from "./lib/account-storage";
import StationVersion from "./components/StationVersion";
import { Studio, StudioProject } from "./pages/Studio";
import StudioMaterialCreate from "./pages/StudioMaterialCreate";
import StudioMaterial from "./pages/StudioMaterial";

const avatarModes: [string, string, LucideIcon][] = [
  ["/avatars", "Animate a portrait", Users],
  ["/talk", "Talk to an avatar", Speech],
  ["/live", "Live camera", Camera],
  ["/video-swap", "Video Swap", ScanFace],
];

const groups: { label: string; items: [string, string, LucideIcon][] }[] = [
  {
    label: "",
    items: [
      ["/chat", "Chat", MessageSquare],
      ["/library", "Library", Images],
    ],
  },
  {
    label: "CREATE",
    items: [
      ["/images", "Images", Image],
      ["/video", "Video", Film],
      ["/audio", "Audio", AudioLines],
      ["/avatars", "Avatars", Users],
    ],
  },
  {
    label: "PRODUCE",
    items: [
      ["/workflows", "Workflows", Workflow],
      ["/studio", "Studio", Sparkles],
    ],
  },
  {
    label: "AUTOMATE",
    items: [["/agents", "Agents", Bot]],
  },
  {
    label: "MANAGE",
    items: [
      ["/home", "Dashboard", LayoutDashboard],
      ["/models", "Models", Box],
      ["/runs", "Runs", Activity],
      ["/memory", "Memory", Layers],
    ],
  },
];
const destinations = [
  ...groups.flatMap((g) => g.items),
  ...avatarModes.slice(1),
  ["/studio/series", "Documentary series", Film],
  ["/coding", "Coding", Code2],
  ["/projects", "Projects", FolderGit2],
  ["/system", "System", Terminal],
  ["/settings", "Settings", Settings2],
] as [string, string, LucideIcon][];
const actions: [string, string, string][] = [
  ["/home", "Review activity", "Inspect, stop or acknowledge"],
  ["/runs", "Active runs", "Open the queue"],
  ["/settings/maintenance", "Backup and upgrade readiness", "SQLite backup"],
];

function Unavailable() {
  const { pathname } = useLocation();
  const name =
    destinations.find(([path]) => path === pathname)?.[1] ?? "Workspace";
  return (
    <>
      <PageTitle eyebrow="WORKSPACE / COMING NEXT" title={name}>
        This capability is part of the Localune roadmap.
      </PageTitle>
      <section className="panel">
        <Empty title={`${name} is not available yet`}>
          The shared run infrastructure is ready. This workspace will become
          available when its executor, permissions, and end-to-end workflow are
          verified.
        </Empty>
      </section>
    </>
  );
}

export default function App() {
  useVideoScreenAwake();
  const [open, setOpen] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  const navigate = useNavigate();
  const location = useLocation();
  const firstPath = useRef(true);
  const [desktopOpen, setDesktopOpen] = useState(true);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [showHistory, setShowHistory] = useState(true);
  const [phone] = useState(() => window.matchMedia?.("(max-width: 720px)"));
  const [compact, setCompact] = useState(!!phone?.matches);
  useEffect(() => {
    if (!phone) return;
    const update = () => {
      setCompact(phone.matches);
      setDrawerOpen(false);
    };
    phone.addEventListener("change", update);
    return () => phone.removeEventListener("change", update);
  }, [phone]);
  const navigationOpen = compact ? drawerOpen : desktopOpen;
  const toggleNavigation = compact ? setDrawerOpen : setDesktopOpen;
  const isAvatar = avatarModes.some(([path]) => path === location.pathname);
  const isChat =
    location.pathname === "/" ||
    location.pathname === "/chat" ||
    location.pathname.startsWith("/chat/");
  const cache = useQueryClient();
  const account = useAccount();
  const administrator = account.mode !== "accounts" || !!account.user?.is_admin;
  const hardware = useHardware();
  const operator = useQuery({
    queryKey: ["operator-auth"],
    queryFn: () => api<OperatorStatus>("/operator-auth"),
    enabled: account.mode === "operator",
  });
  const logout = useMutation({
    mutationFn: async () => {
      if (account.mode === "accounts") return account.signOut?.();
      return api<OperatorStatus>("/operator-auth/logout", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
    },
    onSuccess: () => {
      if (account.mode === "accounts") return;
      clearPrivateBrowserState();
      void cache.invalidateQueries({ queryKey: ["operator-auth"] });
    },
  });
  const sessionActive = Boolean(
    account.mode === "accounts" ||
    (operator.data?.session_required && operator.data.authenticated),
  );
  const page = location.pathname.startsWith("/preview/")
    ? "Website preview"
    : location.pathname.startsWith("/setup/")
      ? "Model setup"
      : (destinations.find(([path]) => path === location.pathname)?.[1] ??
        destinations.find(
          ([path]) =>
            path !== "/" &&
            (location.pathname === path ||
              location.pathname.startsWith(path + "/")),
        )?.[1] ??
        (location.pathname === "/" ? "Chat" : "Workspace"));
  useEffect(() => {
    const listener = (event: KeyboardEvent) => {
      if (
        event.key === "Escape" &&
        !event.defaultPrevented &&
        !document.querySelector('[role="dialog"][data-state="open"]')
      )
        setDrawerOpen(false);
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        if (
          document.querySelector(
            '[role="dialog"][data-state="open"]:not(.command-dialog)',
          )
        )
          return;
        setOpen((value) => !value);
      }
    };
    document.addEventListener("keydown", listener);
    return () => document.removeEventListener("keydown", listener);
  }, []);
  useEffect(() => {
    document.title = `${page} · Localune`;
  }, [page]);
  useEffect(() => {
    if (firstPath.current) {
      firstPath.current = false;
      return;
    }
    setDrawerOpen(false);
    document.getElementById("main")?.focus();
    setAnnouncement(`${page} workspace`);
  }, [location.pathname, page]);
  return (
    <div
      className={`app-shell ${showHistory ? "" : "history-collapsed"} ${isChat ? "conversation-app" : ""} ${navigationOpen ? "navigation-expanded" : ""}`}
    >
      <a
        href="#main"
        className="skip-link"
        onClick={(e) => {
          e.preventDefault();
          document.getElementById("main")?.focus();
        }}
      >
        Skip to workspace
      </a>
      <aside className="sidebar">
        <div className="brand">
          <img className="brand-symbol" src="/station.svg" alt="" />
          <span>Localune</span>
        </div>
        <button
          type="button"
          className="search-button"
          aria-haspopup="dialog"
          aria-expanded={open}
          onClick={() => setOpen(true)}
        >
          <Search size={15} />
          <span>Go to workspace…</span>
          <kbd>Ctrl K</kbd>
        </button>
        <nav id="station-navigation" aria-label="Main navigation">
          {groups.map((group) => (
            <div className="nav-group" key={group.label}>
              {group.label && <div className="nav-label">{group.label}</div>}
              {group.items.map(([path, label, Icon]) => {
                const current =
                  (path === "/chat" && isChat) ||
                  (path === "/avatars" && isAvatar);
                return (
                  <NavLink
                    to={path}
                    className={({ isActive }) =>
                      isActive || current ? "active" : undefined
                    }
                    key={path}
                    title={label}
                    onClick={() => setDrawerOpen(false)}
                  >
                    <Icon size={17} />
                    {label}
                  </NavLink>
                );
              })}
            </div>
          ))}
          <AdvancedWorkspaces />
        </nav>
        <div className="sidebar-bottom">
          {administrator && (
            <NavLink to="/system" title="System">
              <Terminal size={17} />
              System
            </NavLink>
          )}
          <NavLink to="/settings" title="Settings">
            <Settings2 size={17} />
            Settings
          </NavLink>
          <div className="local-card">
            <span
              className={`status-dot ${hardware.isError ? "offline" : ""}`}
            />
            <div>
              Local workstation
              <small>
                {hardware.isPending
                  ? "Connecting…"
                  : hardware.isError
                    ? "Runner unavailable"
                    : "Host Runner connected"}
              </small>
            </div>
            <span className="tiny-tag">LOCAL</span>
          </div>
          <StationVersion />
        </div>
      </aside>
      {compact && drawerOpen && (
        <button
          className="station-navigation-backdrop"
          aria-label="Close navigation"
          onClick={() => setDrawerOpen(false)}
        />
      )}
      <div className="workspace">
        <header className="topbar">
          <div className="workspace-location">
            <Button
              variant="ghost"
              className="station-navigation-toggle"
              aria-label={
                navigationOpen ? "Collapse navigation" : "Expand navigation"
              }
              aria-expanded={navigationOpen}
              aria-controls="station-navigation"
              onClick={() => toggleNavigation((value) => !value)}
            >
              <PanelLeft size={18} />
            </Button>
            {compact && <strong className="chat-wordmark">Localune</strong>}
            <span className="current-page">{page}</span>
            {isChat && (
              <Button
                className="history-switch"
                variant="ghost"
                aria-expanded={showHistory}
                aria-controls="chat-history-panel"
                onClick={() => setShowHistory((visible) => !visible)}
              >
                <History size={16} /> History
              </Button>
            )}
          </div>
          <div className="row">
            <span className="private-label">
              <span className="status-dot" />
              {account.user
                ? account.user.display_name || account.user.username
                : sessionActive
                  ? "Operator session"
                  : "Local workspace"}
            </span>
            {account.user && (
              <NavLink className="text-link" to="/settings/security">
                Account
              </NavLink>
            )}
            {sessionActive ? (
              <Button
                type="button"
                variant="secondary"
                disabled={logout.isPending}
                onClick={() => logout.mutate()}
              >
                <LogOut size={15} />
                {logout.isPending ? "Signing out…" : "Sign out"}
              </Button>
            ) : null}
            <button
              className="icon-button"
              aria-label="Open command palette"
              onClick={() => setOpen(true)}
            >
              <CommandIcon size={17} />
            </button>
          </div>
        </header>
        <div
          id="route-announcer"
          className="sr-only"
          aria-live="polite"
          aria-atomic="true"
        >
          {announcement}
        </div>
        <main
          id="main"
          tabIndex={-1}
          className={isChat ? "conversation-main" : undefined}
        >
          {isAvatar && (
            <nav aria-label="Avatar tools" className="workspace-tabs">
              {avatarModes.map(([path, label, Icon]) => (
                <NavLink key={path} to={path}>
                  <Icon size={16} />
                  {label}
                </NavLink>
              ))}
            </nav>
          )}
          <Routes>
            <Route path="/" element={<Chat assistant />} />
            <Route path="/home" element={<Dashboard />} />
            <Route path="/runs" element={<Runs />} />
            <Route path="/video-swap" element={<VideoSwap />} />
            <Route path="/live" element={<Live />} />
            <Route path="/talk" element={<Talk />} />
            <Route path="/workflows" element={<Workflows />} />
            <Route path="/studio" element={<Studio />} />
            <Route
              path="/studio/projects"
              element={<Studio section="projects" />}
            />
            <Route
              path="/studio/series"
              element={<Studio section="series" />}
            />
            <Route
              path="/studio/materials/new"
              element={<StudioMaterialCreate />}
            />
            <Route path="/studio/materials/:id" element={<StudioMaterial />} />
            <Route path="/studio/new" element={<StudioProject create />} />
            <Route path="/studio/:id" element={<StudioProject />} />
            <Route
              path="/preview/:sourceRunId/:artifactId"
              element={<SitePreview />}
            />
            <Route path="/runs/:id" element={<RunDetail />} />
            <Route path="/coding" element={<Coding />} />
            <Route
              path="/coding/:id"
              element={<CodingSession key={location.pathname} />}
            />
            <Route path="/chat" element={<Chat assistant />} />
            <Route path="/chat/:id" element={<Chat assistant />} />
            <Route
              path="/images"
              element={
                <CreativeWorkspace capability="images">
                  <ImagesWorkspace />
                </CreativeWorkspace>
              }
            />
            <Route path="/library" element={<Library />} />
            <Route path="/library/:id" element={<ArtifactDetail />} />
            <Route
              path="/system"
              element={
                administrator ? (
                  <SystemRoute />
                ) : (
                  <Empty title="Administrator access required">
                    Your account settings are available in Settings.
                  </Empty>
                )
              }
            />
            <Route
              path="/system/diagnostics"
              element={
                administrator ? (
                  <SystemDiagnostics />
                ) : (
                  <Empty title="Administrator access required">
                    Installation diagnostics are managed by your administrator.
                  </Empty>
                )
              }
            />
            <Route path="/settings" element={<Settings />} />
            <Route path="/settings/:section" element={<Settings />} />
            <Route path="/setup/models" element={<ModelSetup />} />
            <Route path="/models" element={<Models />} />
            <Route path="/models/discover" element={<ModelDiscover />} />
            <Route path="/models/:id" element={<ModelDetail />} />
            <Route path="/agents" element={<Agents />} />
            <Route path="/agents/:id" element={<AgentDetail />} />
            <Route path="/memory" element={<Memory />} />
            <Route path="/memory/new" element={<MemoryDetail />} />
            <Route path="/memory/:id" element={<MemoryDetail />} />
            <Route path="/projects" element={<Projects />} />
            <Route path="/projects/new" element={<NewProject />} />
            <Route path="/projects/:id" element={<ProjectDetail />} />
            <Route path="/audio" element={<Audio withCreativeSessions />} />
            <Route
              path="/avatars"
              element={
                <CreativeWorkspace capability="avatars">
                  <Avatars />
                </CreativeWorkspace>
              }
            />
            <Route path="/video" element={<Video withCreativeSessions />} />
            <Route path="*" element={<Unavailable />} />
          </Routes>
        </main>
      </div>
      <Dialog.Root open={open} onOpenChange={setOpen}>
        <Dialog.Portal>
          <Dialog.Overlay className="dialog-overlay" />
          <Dialog.Content className="command-dialog">
            <Dialog.Title className="sr-only">Command palette</Dialog.Title>
            <Dialog.Description className="sr-only">
              Search workspaces and station actions. Press Enter to open.
              Control K toggles this palette; Escape closes it.
            </Dialog.Description>
            <Command>
              <div className="command-input">
                <Search size={18} />
                <Command.Input
                  placeholder="Where would you like to go?"
                  aria-label="Search workspaces and actions"
                />
                <Dialog.Close
                  className="icon-button"
                  aria-label="Close command palette"
                >
                  <X size={16} />
                </Dialog.Close>
              </div>
              <Command.List>
                <Command.Empty>No matching workspace or action.</Command.Empty>
                <Command.Group heading="Actions">
                  {actions
                    .filter(
                      ([path]) =>
                        administrator ||
                        !path.startsWith("/settings/maintenance"),
                    )
                    .map(([path, label, hint]) => (
                      <Command.Item
                        key={path}
                        value={`${label} ${hint}`}
                        onSelect={() => {
                          navigate(path);
                          setOpen(false);
                        }}
                      >
                        <Activity size={18} />
                        {label}
                        <span>{hint} ↵</span>
                      </Command.Item>
                    ))}
                </Command.Group>
                <Command.Group heading="Workspaces">
                  {destinations
                    .filter(
                      ([path]) => administrator || !path.startsWith("/system"),
                    )
                    .map(([path, label, Icon]) => (
                      <Command.Item
                        key={path}
                        value={label}
                        onSelect={() => {
                          navigate(path);
                          setOpen(false);
                        }}
                      >
                        <Icon size={18} />
                        {label}
                        <span>
                          {path === "/coding" || path === "/projects"
                            ? "Advanced workspace ↵"
                            : "Open workspace ↵"}
                        </span>
                      </Command.Item>
                    ))}
                </Command.Group>
              </Command.List>
              <div className="command-footer">
                ↑ ↓ to navigate{" "}
                <span>Ctrl K to open · ↵ to go · esc to close</span>
              </div>
            </Command>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </div>
  );
}
