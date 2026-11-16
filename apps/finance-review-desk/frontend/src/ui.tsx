import * as Dialog from "@radix-ui/react-dialog";
import {
  AlertCircle,
  Check,
  ChevronRight,
  Circle,
  FlaskConical,
  LoaderCircle,
  X,
} from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode } from "react";

export function Button({
  children,
  tone = "outline",
  pending = false,
  className = "",
  ref,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  tone?: "outline" | "primary" | "ghost" | "danger";
  pending?: boolean;
  ref?: React.Ref<HTMLButtonElement>;
}) {
  return (
    <button
      ref={ref}
      type="button"
      {...props}
      className={`button ${tone} ${className}`}
      aria-busy={pending || undefined}
    >
      {pending && (
        <LoaderCircle aria-hidden="true" className="spinner button-spinner" />
      )}
      <span
        className={pending ? "button-content busy-content" : "button-content"}
      >
        {children}
      </span>
    </button>
  );
}

export function Badge({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: "neutral" | "info" | "success" | "warning" | "danger";
}) {
  const Icon =
    tone === "success"
      ? Check
      : tone === "warning" || tone === "danger"
        ? AlertCircle
        : Circle;
  return (
    <span className={`badge ${tone}`}>
      <Icon aria-hidden="true" />
      {children}
    </span>
  );
}

export function Notice({
  children,
  tone = "info",
}: {
  children: ReactNode;
  tone?: "info" | "warning" | "danger";
}) {
  return (
    <div
      className={`notice ${tone}`}
      role={tone === "danger" ? "alert" : undefined}
    >
      <AlertCircle aria-hidden="true" /> <div>{children}</div>
    </div>
  );
}

export function Loading({ children }: { children: ReactNode }) {
  return (
    <p className="inline-status" role="status">
      <LoaderCircle aria-hidden="true" className="spinner" />
      {children}
    </p>
  );
}

export function Timeline({
  children,
  label,
}: {
  children: ReactNode;
  label: string;
}) {
  return (
    <ol className="timeline" tabIndex={0} aria-label={label}>
      {children}
    </ol>
  );
}

export function SectionTitle({
  icon,
  title,
  children,
}: {
  icon: ReactNode;
  title: string;
  children?: ReactNode;
}) {
  return (
    <div className="section-title">
      <div className="section-name">
        <span className="section-icon">{icon}</span>
        <h3>{title}</h3>
      </div>
      {children}
    </div>
  );
}

export function SyntheticBanner() {
  return (
    <div className="synthetic-banner">
      <div className="synthetic-inner">
        <FlaskConical aria-hidden="true" />
        <p>
          <strong>Synthetic data only.</strong> Local COE dispositions.
          Springboard and SAP are disconnected.
        </p>
      </div>
    </div>
  );
}

export function Disclosure({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <details className="disclosure">
      <summary>
        <ChevronRight aria-hidden="true" />
        {title}
      </summary>
      {children}
    </details>
  );
}

export function Diagnostics({ value }: { value: unknown }) {
  return (
    <pre tabIndex={0} aria-label="Technical diagnostics">
      {JSON.stringify(value, null, 2)}
    </pre>
  );
}

export function Modal({
  title,
  description,
  open,
  onOpenChange,
  pending,
  onRestoreFocus,
  children,
}: {
  title: string;
  description: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  pending?: boolean;
  onRestoreFocus: () => void;
  children: ReactNode;
}) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="dialog-overlay" />
        <Dialog.Content
          className="dialog-content"
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            onRestoreFocus();
          }}
          onEscapeKeyDown={(event) => {
            if (pending) event.preventDefault();
          }}
          onInteractOutside={(event) => {
            if (pending) event.preventDefault();
          }}
        >
          <Dialog.Title>{title}</Dialog.Title>
          <Dialog.Description>{description}</Dialog.Description>
          <Dialog.Close asChild>
            <Button
              className="dialog-close icon-button"
              tone="ghost"
              aria-label="Close dialog"
              disabled={pending}
            >
              <X aria-hidden="true" />
            </Button>
          </Dialog.Close>
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
