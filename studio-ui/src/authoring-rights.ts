export interface AuthoringRights {
  /** May change the open workflow. */
  canAuthor: boolean;
  /** The open workflow is read-only because this role builds certified types only. */
  certifiedOnly: boolean;
  /** May open the New workflow dialog. */
  canStart: boolean;
  offersBlank: boolean;
  offersCertified: boolean;
}

/**
 * What a person may author. Building a workflow that is not a certified type needs the
 * `author_uncertified` permission as well as `author`; a session that does not list it,
 * including one from a server that does not know it, builds certified types only.
 */
export function authoringRights(
  permissions: readonly string[],
  workflow: { certified: boolean } | null,
): AuthoringRights {
  const author = permissions.includes("author");
  const anyType = permissions.includes("author_uncertified");
  const certifiedOnly = author && !anyType && !!workflow && !workflow.certified;
  return {
    canAuthor: author && (anyType || !workflow || workflow.certified),
    certifiedOnly,
    canStart: author || anyType,
    offersBlank: anyType,
    offersCertified: author,
  };
}
