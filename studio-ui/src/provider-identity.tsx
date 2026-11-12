import { WorkflowGlyph } from "./workflow-icons";
import azureFunctionsIcon from "./assets/providers/azure-functions.svg";
import snowflakeIcon from "./assets/providers/snowflake.svg";
import { cn } from "./lib/utils";

type ProviderDetails = {
  provider: string;
  service: string;
  mode: "Synthetic fixture" | "Scripted AI" | "Unspecified";
  iconKey: "azure-functions" | "snowflake" | "model" | "api";
};

const knownConnections = new Map<string, ProviderDetails>([
  [
    "azure-function-fixture",
    {
      provider: "Microsoft Azure",
      service: "Azure Functions",
      mode: "Synthetic fixture",
      iconKey: "azure-functions",
    },
  ],
  [
    "snowflake-fixture",
    {
      provider: "Snowflake",
      service: "Snowflake",
      mode: "Synthetic fixture",
      iconKey: "snowflake",
    },
  ],
  [
    "scripted-model",
    {
      provider: "Local",
      service: "Scripted model",
      mode: "Scripted AI",
      iconKey: "model",
    },
  ],
  [
    "synthetic-fixture",
    {
      provider: "Local",
      service: "Synthetic API",
      mode: "Synthetic fixture",
      iconKey: "api",
    },
  ],
]);

const unspecifiedConnection: ProviderDetails = {
  provider: "Unspecified",
  service: "API",
  mode: "Unspecified",
  iconKey: "api",
};

const brandIcons = {
  "azure-functions": azureFunctionsIcon,
  snowflake: snowflakeIcon,
};

export function resolveProvider(connection = "") {
  return {
    id: connection,
    ...(knownConnections.get(connection) ?? unspecifiedConnection),
  };
}

export function ProviderIcon({
  connection,
  size = 18,
  className,
}: {
  connection?: string;
  size?: number;
  className?: string;
}) {
  const { iconKey } = resolveProvider(connection);
  const iconClassName = cn("provider-icon", className);

  if (iconKey === "azure-functions" || iconKey === "snowflake") {
    return (
      <img
        alt=""
        aria-hidden="true"
        className={iconClassName}
        data-provider={iconKey}
        width={size}
        height={size}
        src={brandIcons[iconKey]}
      />
    );
  }

  return (
    <WorkflowGlyph
      kind={iconKey}
      aria-hidden="true"
      className={iconClassName}
      data-provider={iconKey}
      size={size}
    />
  );
}

export function ProviderIdentity({
  connection,
  compact = false,
}: {
  connection?: string;
  compact?: boolean;
}) {
  const { id, service, mode } = resolveProvider(connection);

  return (
    <span
      className={cn(
        "provider-identity",
        compact && "provider-identity-compact",
      )}
      data-connection={id}
    >
      <ProviderIcon connection={connection} size={compact ? 14 : 18} />
      <span className="provider-identity-label">{service}</span>
      <span className="provider-identity-mode">{mode}</span>
    </span>
  );
}
