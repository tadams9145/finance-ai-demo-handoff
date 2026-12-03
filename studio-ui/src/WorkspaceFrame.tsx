import type { ReactNode } from "react";
import {
  Code2,
  History,
  PanelLeft,
  UserRoundCheck,
  Workflow as WorkflowIcon,
} from "lucide-react";

export const workspaceViews = [
  { id: "build", label: "Builder", icon: WorkflowIcon },
  { id: "history", label: "Run history", icon: History },
  { id: "reviews", label: "Review inbox", icon: UserRoundCheck },
  { id: "contract", label: "API & SDK", icon: Code2 },
] as const;
export type WorkspaceView = (typeof workspaceViews)[number]["id"];

export function WorkspaceFrame({
  children,
  view,
  onNavigate,
  libraryOpen,
  onToggleLibrary,
}: {
  children: ReactNode;
  view: WorkspaceView;
  onNavigate: (view: WorkspaceView) => void;
  libraryOpen: boolean;
  onToggleLibrary: () => void;
}) {
  return (
    <div className="workspace-layout">
      <nav className="workspace-nav" aria-label="Workspace views">
        {workspaceViews.map(({ id, label, icon: Icon }) => (
          <button
            type="button"
            key={id}
            className={view === id ? "active" : ""}
            aria-label={label}
            aria-current={view === id ? "page" : undefined}
            aria-controls="studio-main"
            onClick={() => onNavigate(id)}
          >
            <Icon size={17} aria-hidden="true" />
            <span className="workspace-nav-label" aria-hidden="true">
              {label}
            </span>
          </button>
        ))}
        {view === "build" && (
          <>
            <span className="workspace-nav-separator" aria-hidden="true" />
            <button
              type="button"
              data-panel-toggle
              className={`workspace-nav-utility${libraryOpen ? " active" : ""}`}
              aria-label={
                libraryOpen ? "Hide step library" : "Show step library"
              }
              aria-expanded={libraryOpen}
              aria-controls="step-library"
              onClick={onToggleLibrary}
            >
              <PanelLeft size={17} aria-hidden="true" />
              <span className="workspace-nav-label" aria-hidden="true">
                {libraryOpen ? "Hide step library" : "Show step library"}
              </span>
            </button>
          </>
        )}
      </nav>
      <main id="studio-main" className="workspace-content" data-view={view}>
        {children}
      </main>
    </div>
  );
}
