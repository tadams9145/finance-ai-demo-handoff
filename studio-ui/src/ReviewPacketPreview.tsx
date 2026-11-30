import { ClipboardList, FileText } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { ReviewPacketField } from "./ReviewPacketField";
import packet from "./fixtures/m1-acr-packet.json";

const draftLabels: Record<string, string> = {
  scripted_model: "AI draft · Advice only",
  trusted_template: "Template draft · Advice only",
};

export function ReviewPacketPreview() {
  const { caseId, source, candidate, draft } = packet;
  return (
    <details className="review-disclosures">
      <summary>
        <FileText size={15} aria-hidden="true" /> Preview a fictional ACR packet
      </summary>
      <article
        className="review-packet review-packet-preview"
        aria-labelledby="fictional-packet-title"
      >
        <header className="review-packet-header">
          <h3 id="fictional-packet-title">Fictional ACR review packet</h3>
          <Badge variant="outline">Read-only</Badge>
          <dl className="review-packet-context">
            <div>
              <dt>Fixture case</dt>
              <dd>
                <code>{caseId}</code>
              </dd>
            </div>
          </dl>
          <p className="section-description col-span-full">
            This sample uses invented data. Decisions require an eligible
            independent reviewer. Release requires separate authorization.
          </p>
        </header>
        <section
          className="review-proposal"
          aria-labelledby="fictional-packet-fields"
        >
          <h4 className="evidence-heading" id="fictional-packet-fields">
            <ClipboardList size={16} aria-hidden="true" /> Price evidence and
            proposal
          </h4>
          <div className="review-proposal-fields">
            <ReviewPacketField
              label={`Requested price for ${source.item}`}
              origin="Verified fixture source"
              value={`${source.price} ${source.currency}`}
            >
              <p className="section-description">
                Source read <code>{source.route}</code> · Field{" "}
                <code>{source.fieldPath}</code>
              </p>
            </ReviewPacketField>
            <ReviewPacketField
              label={`Proposed price for ${candidate.item}`}
              origin="AI proposal · Needs review"
              value={`${candidate.price} ${candidate.currency}`}
            >
              <p className="section-description">
                Model <code>{candidate.model}</code> · Prompt{" "}
                <code>{candidate.prompt}</code>
              </p>
              <figure className="review-evidence-body mt-2">
                <figcaption className="review-evidence-meta">
                  Source span · {candidate.document} · Normalized text offsets{" "}
                  <code>
                    [{candidate.start}, {candidate.end})
                  </code>{" "}
                  (zero-based, end excluded)
                </figcaption>
                <blockquote>{candidate.excerpt}</blockquote>
              </figure>
            </ReviewPacketField>
            <ReviewPacketField
              label="Review note"
              origin={draftLabels[draft.origin] ?? "Draft · Advice only"}
              value={draft.text}
            />
          </div>
        </section>
      </article>
    </details>
  );
}
