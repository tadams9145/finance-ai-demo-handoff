export interface AuthoringRights {
  /** May change the open workflow. */
  canAuthor: boolean;
  /** The open workflow is read-only because this role builds certified types only. */
  certifiedOnly: boolean;
  /** May publish the open workflow. */
  canPublish: boolean;
  /** May open the New workflow dialog. */
  canStart: boolean;
  offersBlank: boolean;
  offersCertified: boolean;
  /** May open Import. What may then be imported is decided by `importRefusal`. */
  canImport: boolean;
}

/** The workflow types every author may build. Today that is the pricing review alone. */
const certifiedTypes: readonly unknown[] = ["finance-acr-demo-v1"];

export function isCertifiedType(workflowId: unknown): boolean {
  return certifiedTypes.includes(workflowId);
}

/**
 * What a person may author. Building a workflow that is not a certified type needs the
 * `author_uncertified` permission as well as `author`; a session that does not list it,
 * including one from a server that does not know it, builds certified types only.
 * Publishing needs `publish`, and for a workflow that is not a certified type
 * `author_uncertified` as well.
 */
export function authoringRights(
  permissions: readonly string[],
  workflow: { certified: boolean } | null,
): AuthoringRights {
  const author = permissions.includes("author");
  const anyType = permissions.includes("author_uncertified");
  const allowedType = anyType || !workflow || workflow.certified;
  return {
    canAuthor: author && allowedType,
    certifiedOnly: author && !allowedType,
    canPublish: permissions.includes("publish") && allowedType,
    canStart: author,
    // A draft started with `author_uncertified` alone could not be edited.
    offersBlank: author && anyType,
    offersCertified: author,
    canImport: author,
  };
}

/**
 * Why a person may not import one workflow, or null when they may. It is the imported
 * workflow that decides, not the one that is open.
 */
export function importRefusal(
  permissions: readonly string[],
  workflowId: unknown,
): string | null {
  if (!permissions.includes("author"))
    return "Your role cannot import workflows.";
  return permissions.includes("author_uncertified") ||
    isCertifiedType(workflowId)
    ? null
    : "Your role can build certified workflow types only, so this workflow cannot be imported.";
}

/**
 * Sends an import only for a workflow the person may import. The final import goes through
 * here whatever the screen offered: a refused import throws its reason and nothing is sent.
 */
export async function importIfAllowed<T>(
  permissions: readonly string[],
  workflowId: unknown,
  send: () => Promise<T>,
): Promise<T> {
  const refused = importRefusal(permissions, workflowId);
  if (refused) throw new Error(refused);
  return send();
}
