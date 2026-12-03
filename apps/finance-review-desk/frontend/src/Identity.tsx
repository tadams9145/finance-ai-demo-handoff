import { useRef, useState } from "react";
import { ArrowRight, Eye, EyeOff, KeyRound, ShieldCheck } from "lucide-react";
import { Button, Notice } from "./ui";

export function Identity({
  onSignIn,
  pending,
  switching = false,
}: {
  onSignIn: (code: string) => Promise<string>;
  pending: boolean;
  switching?: boolean;
}) {
  const [code, setCode] = useState("");
  const [visible, setVisible] = useState(false);
  const [error, setError] = useState("");
  const [invalid, setInvalid] = useState(false);
  const field = useRef<HTMLInputElement>(null);
  return (
    <form
      noValidate
      className="identity-form"
      onSubmit={async (event) => {
        event.preventDefault();
        if (pending) return;
        if (!code.trim()) {
          setError("Enter the access code supplied by the fixture host.");
          setInvalid(true);
          field.current?.focus();
          return;
        }
        setInvalid(false);
        setError("");
        const problem = await onSignIn(code.trim());
        setCode("");
        setVisible(false);
        setError(problem);
        if (problem) field.current?.focus();
      }}
    >
      {!switching && (
        <>
          <span className="identity-key">
            <KeyRound aria-hidden="true" />
          </span>
          <h2>Sign in to the desk</h2>
          <p>Use an access code supplied by the local fixture host.</p>
        </>
      )}
      <label htmlFor="fixture-code">Fixture access code</label>
      <div className="secret-field">
        <input
          id="fixture-code"
          type={visible ? "text" : "password"}
          value={code}
          autoComplete="current-password"
          ref={field}
          required
          aria-invalid={invalid || undefined}
          aria-describedby={invalid ? "identity-error" : undefined}
          onChange={(event) => {
            setCode(event.target.value);
            setInvalid(false);
            setError("");
          }}
        />
        <Button
          tone="ghost"
          className="icon-button"
          aria-label={visible ? "Hide access code" : "Show access code"}
          onClick={() => setVisible(!visible)}
        >
          {visible ? <EyeOff aria-hidden="true" /> : <Eye aria-hidden="true" />}
        </Button>
      </div>
      {error && (
        <div id="identity-error">
          <Notice tone="danger">{error}</Notice>
        </div>
      )}
      <Button type="submit" tone="primary" disabled={pending} pending={pending}>
        {switching ? "Switch fixture identity" : "Sign in"}
        <ArrowRight aria-hidden="true" />
      </Button>
      {!switching && (
        <p className="identity-caption">
          <ShieldCheck aria-hidden="true" /> Access is scoped to the current
          fixture identity.
        </p>
      )}
    </form>
  );
}
