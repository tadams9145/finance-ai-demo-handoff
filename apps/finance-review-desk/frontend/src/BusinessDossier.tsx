import { useEffect, useRef, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { ClipboardList, FileText, Plus } from "lucide-react";
import type { Change, Dossier } from "./business-api";
import { Button, Disclosure, Notice, SectionTitle } from "./ui";

const moneyFields = [
  ["current", "Current"],
  ["requested", "Requested"],
  ["pc1", "PC1"],
  ["preferred", "Preferred"],
] as const;
const identifier = /^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/;
const acrId = /^ACR-[0-9]{1,24}$/;
const agreementId = /^AGR-[0-9]{1,24}$/;
export const utcInput = (time: Date) =>
  time.toISOString().replace(/\.\d{3}Z$/, "Z");
const newChange = (): Change => ({
  id: "",
  kind: "machine_price",
  current: null,
  requested: null,
  pc1: null,
  preferred: null,
  currency: "USD",
  unit: "each",
  document_id: "",
});
const newDocument = () => ({ id: "", text: "" });
export const emptyDossier = (): Dossier => ({
  acr_id: "",
  revision: 1,
  agreement_id: "",
  division: "DEMO",
  source_as_of: "",
  effective_on: "",
  opa_status: "none",
  policy_id: "demo-machine-v1",
  coverage_complete: false,
  documents: [newDocument()],
  changes: [newChange()],
});

export function exampleDossier(now: Date): Dossier {
  const dossier: Dossier = {
    ...emptyDossier(),
    acr_id: "ACR-5101",
    agreement_id: "AGR-8101",
    source_as_of: utcInput(now),
    effective_on: now.toISOString().slice(0, 10),
    coverage_complete: true,
    changes: [
      {
        ...newChange(),
        id: "LINE-1",
        current: "100.00",
        requested: "120.00",
        pc1: "110.00",
        preferred: "115.00",
        document_id: "DOC-1",
      },
    ],
  };
  const {
    acr_id,
    revision,
    agreement_id,
    division,
    source_as_of,
    effective_on,
    opa_status,
  } = dossier;
  return {
    ...dossier,
    documents: [
      {
        id: "DOC-1",
        text: [
          [
            "ACR",
            acr_id,
            revision,
            agreement_id,
            division,
            source_as_of,
            effective_on,
            opa_status,
          ].join("|"),
          "CHANGE|LINE-1|machine_price|100.00|120.00|110.00|115.00|USD|each",
        ].join("\n"),
      },
    ],
  };
}

export function validateDossier(
  dossier: Dossier,
  reason: string,
  generation: number,
) {
  const errors: Record<string, string> = {};
  if (!acrId.test(dossier.acr_id))
    errors.acr_id = "Enter ACR- followed by 1–24 digits.";
  if (!agreementId.test(dossier.agreement_id))
    errors.agreement_id = "Enter AGR- followed by 1–24 digits.";
  if (!Number.isSafeInteger(dossier.revision) || dossier.revision < 1)
    errors.revision = "Enter a positive whole revision number.";
  if (
    !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|\+00:00)$/.test(
      dossier.source_as_of,
    ) ||
    !Number.isFinite(Date.parse(dossier.source_as_of))
  )
    errors.source_as_of =
      "Enter a source timestamp in UTC, such as 2026-11-16T12:00:00Z.";
  if (
    !/^\d{4}-\d{2}-\d{2}$/.test(dossier.effective_on) ||
    !Number.isFinite(Date.parse(dossier.effective_on))
  )
    errors.effective_on = "Enter an effective date in YYYY-MM-DD format.";
  if (generation && !reason.trim())
    errors.reason = "Explain the material source change.";
  for (const [index, document] of dossier.documents.entries()) {
    if (!identifier.test(document.id))
      errors[`doc-${index}-id`] = "Enter a valid document ID.";
    if (!document.text.trim())
      errors[`doc-${index}-text`] = "Paste the synthetic ACR and change lines.";
    else if (document.text.length > 2000)
      errors[`doc-${index}-text`] =
        "Use at most 2,000 characters per document.";
  }
  for (const [index, change] of dossier.changes.entries()) {
    if (!identifier.test(change.id))
      errors[`change-${index}-id`] = "Enter a valid change ID.";
    if (!dossier.documents.some(({ id }) => id && id === change.document_id))
      errors[`change-${index}-document_id`] =
        "Enter one of the source document IDs above.";
  }
  return errors;
}

export function BusinessDossier({
  initial,
  generation,
  locked,
  saving,
  onSave,
  onClose,
  onDirty,
}: {
  initial: Dossier;
  generation: number;
  locked: boolean;
  saving: boolean;
  onSave: (dossier: Dossier, reason: string) => void;
  onClose: (dirty: boolean) => void;
  onDirty: (dirty: boolean) => void;
}) {
  const [dossier, setDossier] = useState(initial);
  const [revision, setRevision] = useState(String(initial.revision));
  const [reason, setReason] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [documentKeys, setDocumentKeys] = useState(() =>
    initial.documents.map((_, index) => index),
  );
  const [changeKeys, setChangeKeys] = useState(() =>
    initial.changes.map((_, index) => index),
  );
  const key = useRef(initial.changes.length + initial.documents.length);
  const form = useRef<HTMLFormElement>(null);
  const disabled = locked || saving;
  const dirty =
    dossier !== initial ||
    revision !== String(initial.revision) ||
    Boolean(reason);
  const patch = <K extends keyof Dossier>(name: K, value: Dossier[K]) =>
    setDossier((current) => ({ ...current, [name]: value }));
  const updateChange = (index: number, partial: Partial<Change>) =>
    patch(
      "changes",
      dossier.changes.map((change, position) =>
        position === index ? { ...change, ...partial } : change,
      ),
    );
  const updateDocument = (
    index: number,
    partial: Partial<Dossier["documents"][number]>,
  ) =>
    patch(
      "documents",
      dossier.documents.map((document, position) =>
        position === index ? { ...document, ...partial } : document,
      ),
    );

  useEffect(() => {
    onDirty(dirty);
    return () => onDirty(false);
  }, [dirty, onDirty]);

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (disabled) return;
    const payload = { ...dossier, revision: Number(revision) };
    const next = validateDossier(payload, reason, generation);
    setErrors(next);
    const field = form.current?.querySelector<HTMLElement>(
      `[name="${Object.keys(next)[0]}"]`,
    );
    if (Object.keys(next).length) field?.focus();
    else onSave(payload, reason.trim());
  }

  const field = (name: string, label: string, control: ReactNode) => (
    <div className="business-field">
      <label htmlFor={`dossier-${name}`}>{label}</label>
      {control}
      {errors[name] && (
        <p id={`dossier-${name}-error`} className="field-error">
          {errors[name]}
        </p>
      )}
    </div>
  );
  const attributes = (name: string) => ({
    id: `dossier-${name}`,
    name,
    "aria-invalid": Boolean(errors[name]) || undefined,
    "aria-describedby": errors[name] ? `dossier-${name}-error` : undefined,
  });
  const input = (
    name: string,
    label: string,
    value: string,
    change: (value: string) => void,
    options: React.InputHTMLAttributes<HTMLInputElement> = {},
  ) =>
    field(
      name,
      label,
      <input
        {...options}
        {...attributes(name)}
        value={value}
        onChange={(event) => change(event.target.value)}
      />,
    );

  return (
    <article className="detail panel">
      <header className="detail-header">
        <div>
          <h2 tabIndex={-1} id="business-detail-heading">
            {generation ? "Update source dossier" : "New source dossier"}
          </h2>
          <p>
            Record the structured changes and the synthetic source text that
            supports them.
          </p>
        </div>
      </header>
      <form noValidate ref={form} onSubmit={save} className="detail-body">
        <section className="detail-card">
          <SectionTitle
            icon={<ClipboardList aria-hidden="true" />}
            title="Source facts"
          >
            {!generation && (
              <Button
                disabled={disabled || dirty}
                onClick={() => setDossier(exampleDossier(new Date()))}
              >
                Load synthetic example
              </Button>
            )}
          </SectionTitle>
          <p className="helper">
            Demo policy <code>{dossier.policy_id}</code> · Division{" "}
            {dossier.division}
          </p>
          <fieldset className="business-fieldset" disabled={disabled}>
            <div className="business-fields">
              {input(
                "acr_id",
                "ACR ID",
                dossier.acr_id,
                (value) => patch("acr_id", value),
                { required: true, maxLength: 64, readOnly: generation > 0 },
              )}
              {input("revision", "Source revision", revision, setRevision, {
                required: true,
                inputMode: "numeric",
                maxLength: 12,
              })}
              {input(
                "agreement_id",
                "Agreement ID",
                dossier.agreement_id,
                (value) => patch("agreement_id", value),
                { required: true, maxLength: 64 },
              )}
              {input(
                "source_as_of",
                "Source timestamp (UTC)",
                dossier.source_as_of,
                (value) => patch("source_as_of", value),
                {
                  required: true,
                  placeholder: "2026-11-16T12:00:00Z",
                  maxLength: 32,
                },
              )}
              {input(
                "effective_on",
                "Effective date",
                dossier.effective_on,
                (value) => patch("effective_on", value),
                { required: true, placeholder: "YYYY-MM-DD", maxLength: 10 },
              )}
            </div>
            <fieldset className="business-fieldset">
              <legend>OPA status</legend>
              <div className="actions">
                {(
                  [
                    ["none", "No in-flight OPA"],
                    ["in_flight", "OPA in flight"],
                  ] as const
                ).map(([value, label]) => (
                  <label className="business-choice" key={value}>
                    <input
                      type="radio"
                      name="opa_status"
                      checked={dossier.opa_status === value}
                      onChange={() => patch("opa_status", value)}
                    />
                    {label}
                  </label>
                ))}
              </div>
            </fieldset>
            <label className="business-choice">
              <input
                type="checkbox"
                checked={dossier.coverage_complete}
                onChange={(event) =>
                  patch("coverage_complete", event.target.checked)
                }
              />
              Source coverage is complete
            </label>
          </fieldset>
        </section>
        <section className="detail-card">
          <SectionTitle
            icon={<FileText aria-hidden="true" />}
            title="Source documents"
          />
          <p className="helper">
            Paste up to 4 synthetic plain-text documents and 2,000 characters
            per document.
          </p>
          <Disclosure title="Supported source format">
            <p className="helper">
              Use one ACR header followed by CHANGE lines. Separate fields with
              a pipe. Use MISSING for absent amounts.
            </p>
            <pre tabIndex={0} aria-label="Synthetic source format example">
              {
                exampleDossier(new Date("2026-11-16T12:00:00Z")).documents[0]
                  .text
              }
            </pre>
          </Disclosure>
          {dossier.documents.map((document, index) => (
            <fieldset
              key={documentKeys[index]}
              className="business-fieldset business-entry"
              disabled={disabled}
            >
              <legend>Document {index + 1}</legend>
              {input(
                `doc-${index}-id`,
                "Document ID",
                document.id,
                (value) => updateDocument(index, { id: value }),
                { required: true, maxLength: 64 },
              )}
              {field(
                `doc-${index}-text`,
                "Source text",
                <textarea
                  {...attributes(`doc-${index}-text`)}
                  className="mono"
                  required
                  maxLength={2000}
                  value={document.text}
                  onChange={(event) =>
                    updateDocument(index, { text: event.target.value })
                  }
                />,
              )}
              <div className="actions business-entry-actions">
                <span className="helper">
                  {document.text.length} / 2,000 characters
                </span>
                {dossier.documents.length > 1 && (
                  <Button
                    tone="ghost"
                    onClick={() => {
                      patch(
                        "documents",
                        dossier.documents.filter(
                          (_, position) => index !== position,
                        ),
                      );
                      setDocumentKeys(
                        documentKeys.filter(
                          (_, position) => index !== position,
                        ),
                      );
                      setErrors({});
                      form.current
                        ?.querySelector<HTMLButtonElement>(
                          "#add-source-document",
                        )
                        ?.focus();
                    }}
                  >
                    Remove document {index + 1}
                  </Button>
                )}
              </div>
            </fieldset>
          ))}
          <Button
            id="add-source-document"
            disabled={disabled || dossier.documents.length >= 4}
            onClick={() => {
              patch("documents", [...dossier.documents, newDocument()]);
              setDocumentKeys([...documentKeys, key.current++]);
            }}
          >
            <Plus aria-hidden="true" /> Add document
          </Button>
        </section>
        <section className="detail-card">
          <SectionTitle
            icon={<ClipboardList aria-hidden="true" />}
            title="Change lines"
          />
          <p className="helper">
            Enter up to 8 changes. Leave missing prices blank. Use explicit
            decimal strings such as 0.00 for known amounts.
          </p>
          {dossier.changes.map((change, index) => (
            <fieldset
              key={changeKeys[index]}
              className="business-fieldset business-entry"
              disabled={disabled}
            >
              <legend>Change line {index + 1}</legend>
              <div className="business-fields">
                {input(
                  `change-${index}-id`,
                  "Change ID",
                  change.id,
                  (value) => updateChange(index, { id: value }),
                  { required: true, maxLength: 64 },
                )}
                {input(
                  `change-${index}-document_id`,
                  "Source document ID",
                  change.document_id,
                  (value) => updateChange(index, { document_id: value }),
                  { required: true, maxLength: 64 },
                )}
              </div>
              <fieldset className="business-fieldset">
                <legend>Change type</legend>
                <div className="actions">
                  {(
                    [
                      ["machine_price", "Machine price"],
                      ["simple_add", "Simple add"],
                    ] as const
                  ).map(([value, label]) => (
                    <label className="business-choice" key={value}>
                      <input
                        type="radio"
                        name={`kind-${changeKeys[index]}`}
                        checked={change.kind === value}
                        onChange={() => updateChange(index, { kind: value })}
                      />
                      {label}
                    </label>
                  ))}
                </div>
              </fieldset>
              <div className="business-fields">
                {moneyFields.map(([name, label]) => (
                  <div key={name}>
                    {input(
                      `change-${index}-${name}`,
                      label,
                      change[name] ?? "",
                      (value) => updateChange(index, { [name]: value || null }),
                      { inputMode: "decimal", maxLength: 24 },
                    )}
                  </div>
                ))}
                {input(
                  `change-${index}-currency`,
                  "Currency",
                  change.currency,
                  (value) => updateChange(index, { currency: value }),
                  { maxLength: 8 },
                )}
                {input(
                  `change-${index}-unit`,
                  "Unit",
                  change.unit,
                  (value) => updateChange(index, { unit: value }),
                  { maxLength: 16 },
                )}
              </div>
              {dossier.changes.length > 1 && (
                <Button
                  tone="ghost"
                  onClick={() => {
                    patch(
                      "changes",
                      dossier.changes.filter(
                        (_, position) => index !== position,
                      ),
                    );
                    setChangeKeys(
                      changeKeys.filter((_, position) => index !== position),
                    );
                    setErrors({});
                    form.current
                      ?.querySelector<HTMLButtonElement>("#add-change-line")
                      ?.focus();
                  }}
                >
                  Remove change line {index + 1}
                </Button>
              )}
            </fieldset>
          ))}
          <Button
            id="add-change-line"
            disabled={disabled || dossier.changes.length >= 8}
            onClick={() => {
              patch("changes", [...dossier.changes, newChange()]);
              setChangeKeys([...changeKeys, key.current++]);
            }}
          >
            <Plus aria-hidden="true" /> Add change line
          </Button>
        </section>
        <section className="detail-card">
          {generation > 0 &&
            field(
              "reason",
              "Reason for updating this dossier",
              <textarea
                {...attributes("reason")}
                required
                disabled={disabled}
                maxLength={240}
                value={reason}
                onChange={(event) => setReason(event.target.value)}
              />,
            )}
          {Object.keys(errors).length > 0 && (
            <Notice tone="danger">Review the fields marked above.</Notice>
          )}
          <div className="actions">
            <Button
              type="submit"
              tone="primary"
              disabled={disabled}
              pending={saving}
            >
              {generation ? "Save source update" : "Save source dossier"}
            </Button>
            <Button disabled={saving} onClick={() => onClose(dirty)}>
              Close editor
            </Button>
          </div>
        </section>
      </form>
    </article>
  );
}
