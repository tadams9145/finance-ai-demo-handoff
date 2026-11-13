import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { Workflow } from "./types";
import { newWorkflow, validWorkflowId } from "./workflow-authoring";

export function NewWorkflowDialog({
  open,
  busy,
  error,
  onOpenChange,
  onCreate,
  restoreFocus,
}: {
  open: boolean;
  busy: boolean;
  error: string;
  onOpenChange: (open: boolean) => void;
  onCreate: (spec: Workflow) => void;
  restoreFocus: () => void;
}) {
  const [name, setName] = useState("");
  const [id, setId] = useState("");
  const [description, setDescription] = useState("");
  const [invalid, setInvalid] = useState<"name" | "id" | null>(null);
  const nameRef = useRef<HTMLInputElement>(null);
  const idRef = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (!open) {
      setName("");
      setId("");
      setDescription("");
      setInvalid(null);
    }
  }, [open]);
  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!busy) onOpenChange(next);
      }}
    >
      <DialogContent
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          restoreFocus();
        }}
      >
        <DialogHeader>
          <DialogTitle>New workflow</DialogTitle>
          <DialogDescription>
            Create a local draft with a Save result step. Add inputs and connect
            steps before publishing.
          </DialogDescription>
        </DialogHeader>
        <form
          noValidate
          className="workflow-input-form"
          aria-busy={busy}
          onSubmit={(event) => {
            event.preventDefault();
            if (busy) return;
            if (!name.trim()) {
              setInvalid("name");
              nameRef.current?.focus();
            } else if (!validWorkflowId(id)) {
              setInvalid("id");
              idRef.current?.focus();
            } else {
              setInvalid(null);
              onCreate(newWorkflow(id, name.trim(), description.trim()));
            }
          }}
        >
          <Field label="Workflow name" htmlFor="new-workflow-name">
            <Input
              id="new-workflow-name"
              ref={nameRef}
              value={name}
              maxLength={80}
              required
              readOnly={busy}
              aria-invalid={invalid === "name"}
              aria-describedby={
                invalid === "name" ? "new-workflow-error" : undefined
              }
              onChange={(event) => {
                setName(event.target.value);
                setInvalid(null);
              }}
            />
          </Field>
          <Field label="Workflow ID" htmlFor="new-workflow-id">
            <Input
              id="new-workflow-id"
              ref={idRef}
              value={id}
              maxLength={64}
              required
              readOnly={busy}
              spellCheck={false}
              autoComplete="off"
              aria-invalid={invalid === "id"}
              aria-describedby={`new-workflow-id-help${invalid === "id" ? " new-workflow-error" : ""}`}
              onChange={(event) => {
                setId(event.target.value);
                setInvalid(null);
              }}
            />
            <p id="new-workflow-id-help" className="field-hint">
              Start with a lowercase letter. Use lowercase letters, digits,
              hyphens, underscores or periods.
            </p>
          </Field>
          <Field
            label="Description (optional)"
            htmlFor="new-workflow-description"
          >
            <Textarea
              id="new-workflow-description"
              className="resize-none"
              rows={3}
              maxLength={400}
              value={description}
              readOnly={busy}
              onChange={(event) => setDescription(event.target.value)}
            />
          </Field>
          {(invalid || error) && (
            <p id="new-workflow-error" role="alert" className="inline-error">
              {invalid === "name"
                ? "Enter a workflow name."
                : invalid === "id"
                  ? "Enter a workflow ID in the format shown above."
                  : error}
            </p>
          )}
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              disabled={busy}
              onClick={() => onOpenChange(false)}
            >
              Cancel
            </Button>
            <Button type="submit" disabled={busy} aria-busy={busy}>
              Create draft
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
