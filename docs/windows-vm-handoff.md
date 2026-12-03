# Pricing demo transfer to the Ecolab Windows VM

Steps 1 and 7 run against the local Studio. Steps 2–6 can run on the hosted Studio after sandbox authorization and the hosted checks below. The model stays scripted, telemetry stays disabled, and data stays synthetic. The single Linux container keeps SQLite on its writable local disk. Container replacement or restart resets the demo.

## 1. Transfer the reviewed source

On the source Mac, from the repository root, finish the local qualification and record the reviewed full commit SHA. Check that the branch tip equals that SHA. A bundle includes the branch's Git history, so use the approved transfer channel for the repository and its history. Share the commit SHA and bundle's SHA-256 separately through the approved handoff record.

```bash
set -euo pipefail
reviewed_sha='<tested and reviewed full commit SHA>'
test "$(git branch --show-current)" = main
test "$(git rev-parse HEAD)" = "$reviewed_sha"
test -z "$(git status --porcelain)"
mkdir -p .demo-tmp/windows-transfer
git -c gc.auto=0 bundle create .demo-tmp/windows-transfer/pricing-demo.bundle refs/heads/main
git bundle verify .demo-tmp/windows-transfer/pricing-demo.bundle
shasum -a 256 .demo-tmp/windows-transfer/pricing-demo.bundle
```

In PowerShell on the VM, put the bundle in an operator-approved staging directory. Use an empty directory for the bare verification repository. Replace both placeholder values with the independently supplied values.

```powershell
$expectedSha = '<reviewed full commit SHA>'
$expectedHash = '<bundle SHA-256>'
$bundle = (Resolve-Path .\pricing-demo.bundle).Path
if ((Get-FileHash -Algorithm SHA256 $bundle).Hash -ine $expectedHash) {
    throw 'Bundle checksum failed'
}
git -c gc.auto=0 init --bare .\pricing-transfer-verify.git
if ($LASTEXITCODE) { throw 'Could not initialize verification repository' }
git -C .\pricing-transfer-verify.git bundle verify $bundle
if ($LASTEXITCODE) { throw 'Git bundle verification failed' }
git -c gc.auto=0 -C .\pricing-transfer-verify.git fetch $bundle refs/heads/main:refs/heads/main
if ($LASTEXITCODE) { throw 'Git bundle import failed' }
$actualSha = git -C .\pricing-transfer-verify.git rev-parse refs/heads/main
if ($LASTEXITCODE -or $actualSha -cne $expectedSha) { throw 'Commit SHA mismatch' }
git -c gc.auto=0 -C .\pricing-transfer-verify.git archive --format=zip --output="$PWD\pricing-deploy.zip" refs/heads/main deploy/main.bicep
if ($LASTEXITCODE) { throw 'Could not extract the verified deployment template' }
Expand-Archive .\pricing-deploy.zip -DestinationPath .\pricing-deploy
wsl --list --verbose
```

Use an already approved WSL2 distribution or a separate approved Linux build machine. Git checkout and image build happen on Linux because the Studio uses `fcntl` and the developer package uses a Git symlink. Copy the bundle using the approved transfer method and recheck its hash. Create the checkout on the Linux filesystem.

```bash
set -euo pipefail
expected_sha='<reviewed full commit SHA>'
expected_hash='<bundle SHA-256>'
bundle='<absolute Linux path to transferred bundle>'
printf '%s  %s\n' "${expected_hash,,}" "$bundle" | sha256sum --check
git -c gc.auto=0 clone --branch main "$bundle" pricing-demo
cd pricing-demo
test "$(git rev-parse HEAD)" = "$expected_sha"
test -L packages/eva-workflow-dev/src/studio_lab
test -z "$(git status --porcelain)"
```

## 2. Verify the image locally (D4)

Preflight on Linux with `git --version`, `docker version`, `docker buildx version`, and `curl --version`. Confirm the engine builds and runs Linux/amd64 and that the approved base-image and package sources are reachable. Ask the operator to supply any missing prerequisites. Local steps 1 and 7 use the Python 3.12, uv, Node 22/npm, and local wheel instructions in the demo script. [Demo script](demo-script.md)

Build from the verified checkout. Record the resulting image ID with the source SHA.

```bash
image="pricing-studio:${expected_sha}"
docker build --platform linux/amd64 --tag "$image" .
docker image inspect --format '{{.Id}} {{.Os}}/{{.Architecture}} {{.Config.User}}' "$image"
docker run --rm --entrypoint id "$image" -u
docker run --rm --entrypoint id "$image" -g
```

Both numeric IDs must be `10001`. Run the image in the foreground on an operator-approved isolated engine. Check that port 18080 is free, or choose a free loopback port and use it in both terminals. The first terminal creates a disposable key with an approved host Python 3.12 installation and passes its variable name to Docker. Keep shell tracing disabled and use status-only inspection.

```bash
(
  set -euo pipefail
  set +x
  EVA_STORE_MAC_KEY="$(python3.12 -c 'import secrets; print(secrets.token_hex(32))')"
  export EVA_STORE_MAC_KEY
  docker run --rm --name pricing-studio-d4 \
    --publish 127.0.0.1:18080:8080 --env EVA_STORE_MAC_KEY \
    --env STUDIO_ALLOWED_HOSTS=localhost \
    --env STUDIO_PUBLIC_BASE_URL=https://localhost "$image"
)
```

Use a second Linux terminal for status checks while the container is running.

```bash
set -euo pipefail
base='http://localhost:18080'
curl --fail --silent --show-error --retry 15 --retry-all-errors --retry-delay 1 \
  --header 'Host: localhost' --max-time 2 --output /dev/null --write-out 'healthz %{http_code}\n' "$base/healthz"
for path in / /api/session; do
  code=$(curl --silent --show-error --header 'Host: localhost' --max-time 2 \
    --output /dev/null --write-out '%{http_code}' "$base$path")
  printf '%s %s\n' "$path" "$code"
  test "$code" = 401
done
```

Stop the foreground command with Ctrl+C. Verify the owned container and loopback listener are gone, then check that the image refuses local sign-in on its configured nonloopback address.

```bash
test -z "$(docker ps -aq --filter 'name=^/pricing-studio-d4$')"
if curl --silent --max-time 2 --output /dev/null http://localhost:18080/healthz; then
  echo 'The D4 loopback listener is still responding' >&2
  exit 1
fi
if docker run --rm --env STUDIO_SIGN_IN_MODE=local "$image"; then
  echo 'The image accepted nonloopback local sign-in' >&2
  exit 1
fi
```

Confirm the last command printed the explicit nonloopback local-mode refusal. Record the refusal, loopback status codes, image ID, UID/GID and verified cleanup. Continue to Azure only after D4 passes.

## 3. Obtain authorization and confirm inventory

Before any Azure commands, the operator must confirm the tenant, subscription, sandbox resource group, location, permission to use the registry and workspace, approved ingress/DNS route, and acknowledgement by the customer's security contact. The supplied inventory suggests subscription `000e4263-a9fe-4a29-be13-5240505ec985`, group `eva-force-001-d`, registry `financeaiacrdev`, workspace `000e4263-a9fe-4a29-be13-5240505ec985-EVA-FORCE-001-D-EUS2`, and location `eastus2`. Use these as discovery hints. Inventory role IDs or listed principals do not establish the operator's access.

After authorization, use Azure CLI and standalone Bicep on an approved machine, plus PowerShell 7.4+ with `Az.Accounts` and `Az.Resources` for secret-bearing deployments. Azure CLI and Az PowerShell have separate sessions. Confirm exact matching tenant and subscription in both. From PowerShell in the approved Windows staging directory, set the operator-approved values:

```powershell
if ($PSVersionTable.PSVersion -lt [version]'7.4') { throw 'PowerShell 7.4 or later is required' }
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$subscription = '<approved subscription ID>'
$group = '<approved sandbox resource group>'
$location = '<approved Azure location>'
$tenant = '<approved Entra tenant ID>'
$client = '<approved existing single-tenant application client ID>'
$registry = '<approved existing registry name>'
$workspace = '<approved existing Log Analytics workspace name>'
$environment = '<approved ACA environment name>'
$app = '<fresh approved ACA app name>'
$identity = '<fresh approved pull identity name>'
$reuseEnvironment = $false # Set $true only for an explicitly approved existing ACA environment.
$tags = @{ } # Populate with operator-approved standard tags for demo-created resources.
$deploymentPrefix = '<unique approved deployment name prefix>'
$repo = '<fresh dedicated ACR repository path for this run>'
$evidencePath = '<new path in the operator-owned approved evidence directory>'

az version
bicep --version
Get-Module -ListAvailable Az.Accounts, Az.Resources | Select-Object Name, Version
az login --tenant $tenant --output none
az account set --subscription $subscription
az account show --query "{subscription:id,tenant:tenantId}" --output json
Connect-AzAccount -Tenant $tenant -Subscription $subscription | Out-Null
Get-AzContext | Select-Object @{N='Subscription';E={$_.Subscription.Id}}, @{N='Tenant';E={$_.Tenant.Id}}

az group show --subscription $subscription --name $group --query "{id:id,location:location}"
az resource list --subscription $subscription --resource-group $group `
    --query "[].{name:name,type:type,location:location}"
az acr show --subscription $subscription --resource-group $group --name $registry `
    --query "{id:id,loginServer:loginServer,mode:roleAssignmentMode,publicAccess:publicNetworkAccess}"
az acr config authentication-as-arm show --subscription $subscription --registry $registry
az monitor log-analytics workspace show --subscription $subscription --resource-group $group `
    --workspace-name $workspace --query "{id:id,location:location}"
```

The registry must be configured for the managed identity's registry-scoped `AcrPull` role and accept ARM-audience authentication. An ABAC repository-permissions registry needs its own approved plan. Confirm the approved existing environment is in the same sandbox and app location, reaches the registry and approved clients, and already sends the intended logs to the approved workspace. Review this via `az containerapp env show` with query fields for the destination and workspace customer ID only, and confirm the existing network design. A DSR environment requires explicit approval like any other. Before creating a dedicated environment, confirm the network shape, external HTTPS ingress and policy effects, including whether the provider creates an infrastructure resource group or resources outside the sandbox. ARM what-if can omit provider side effects. Stop if every Azure write cannot be confined to the authorized group. Use an approved existing environment only when this scope can be established. Stop for a new review if connectivity needs shared network changes. Confirm the app and identity names are unused, and the environment name is unused if creating it. Preserve the read-only preflight evidence.

The deployer needs rights for the exact scoped resources and registry role assignment. For a dedicated environment, ARM resolves the existing workspace customer ID and shared key into its built-in Log Analytics configuration. Confirm workspace read and `Microsoft.OperationalInsights/workspaces/sharedKeys/action` permissions with the operator and stop if either is missing. Keep shared key values out of discovery commands and readback. The image publisher needs rights in the approved dedicated ACR repository. Confirm the approved Windows browser can reach the intended HTTPS origin and sign in. Leave shared storage, networks, databases, and DSR resources untouched.

## 4. Stage the image and configure interactive sign-in

In the same approved Linux build environment used for D4, authenticate to the approved tenant/subscription with Azure CLI and verify it. Use the dedicated repository created by this push. Record the remote reference only after the image push and remote digest readback succeed. Keep registry authentication in the approved credential store on that isolated build environment.

```bash
set -euo pipefail
subscription='<approved subscription ID>'
tenant='<approved Entra tenant ID>'
group='<approved sandbox resource group>'
registry='<approved existing registry name>'
repo='<fresh dedicated ACR repository path for this run>'
az login --tenant "$tenant" --output none
az account set --subscription "$subscription"
az account show --query '{subscription:id,tenant:tenantId}'
login_server=$(az acr show --subscription "$subscription" --resource-group "$group" \
  --name "$registry" --query loginServer --output tsv)
az acr login --name "$registry" --subscription "$subscription"
docker tag "$image" "$login_server/$repo:$expected_sha"
docker push "$login_server/$repo:$expected_sha"
digest=$(az acr repository show --subscription "$subscription" --name "$registry" \
  --image "$repo:$expected_sha" --query digest --output tsv)
[[ "$digest" =~ ^sha256:[a-f0-9]{64}$ ]]
printf '%s/%s@%s\n' "$login_server" "$repo" "$digest"
```

The Azure operator or tenant administrator owns tenant configuration and supplies an existing single-tenant Web app registration, its client credential through the approved secret channel, and its enterprise application. Configure **Assignment required** on the enterprise application. Expose app roles with these exact values and assign approved identities using the appropriate role: `Developer`, `Analyst`, `ReleaseOwner`, `Requester`, `Reviewer`. Use distinct subjects for the analyst and release owner and for requester and reviewer. Configure Web interactive sign-in and ID token issuance as required for the approved Easy Auth flow. The ID token must carry each person's tenant object ID and their app roles. Use separate browser profiles for the approved role holders. Configure the exact Web callback reported by the closed deployment below. The browser entry point is `/.auth/login/aad`. Use the normal interactive Entra authorization flow and the enterprise app's policies.

Deploy the closed app first with `enableExternalIngress = $false`. The template then creates the auth configuration, including the HTTPS-only Entra provider. The first deployment omits all ingress, including internal ingress. Verify the absent ingress property and installed auth child before opening ingress. If the approved cloud instance differs from public Azure, stop for template review of the issuer and DNS model. Run in an approved non-recording PowerShell session with command/HTTP debug off, using an approved secret input prompt. The Az.Resources cmdlets bind the in-memory SecureString values directly to the compiled template’s named dynamic parameters. Do not run deployment commands with a secret in CLI arguments, a parameter file or a transcript. Compile with an approved Bicep version supporting object spread, and check the dynamic parameter names supported by the installed Az.Resources version. If Azure refuses auth configuration while the app has no ingress, keep ingress closed and return to the operator. Keep the same parameter object through both phases. Generate the MAC key in the deployment session and clear the variables in the `finally` block after the second phase or abort.

```powershell
$imageRef = '<read-back ACR image reference including @sha256:digest>'
$loginServer = az acr show --subscription $subscription --resource-group $group --name $registry --query loginServer --output tsv
$imagePattern = '^{0}/{1}@sha256:[0-9a-f]{{64}}$' -f [regex]::Escape($loginServer), [regex]::Escape($repo)
if ($imageRef -cnotmatch $imagePattern) { throw 'A verified digest in the dedicated sandbox registry repository is required' }
$imageRepositoryAndDigest = $imageRef.Substring($loginServer.Length + 1)
$template = Join-Path $PWD 'pricing-deploy/deploy/main.bicep'
$templateJson = Join-Path $PWD 'pricing-deploy/main.json'
New-Item -ItemType Directory -Force (Split-Path $templateJson) | Out-Null
bicep build $template --outfile $templateJson

$groupId = "/subscriptions/$subscription/resourceGroups/$group"
$registryId = "$groupId/providers/Microsoft.ContainerRegistry/registries/$registry"
$expectedAppId = "$groupId/providers/Microsoft.App/containerApps/$app"
$allowedIds = @(
    $expectedAppId
    "$expectedAppId/authConfigs/current"
    "$groupId/providers/Microsoft.ManagedIdentity/userAssignedIdentities/$identity"
)
if (!$reuseEnvironment) {
    $allowedIds += "$groupId/providers/Microsoft.App/managedEnvironments/$environment"
}
$roleIdPattern = '^{0}/providers/Microsoft.Authorization/roleAssignments/[0-9a-f-]{{36}}$' -f [regex]::Escape($registryId)
function Confirm-ScopedWhatIf([string]$name, [hashtable]$parameters) {
    $options = @{ Name = $name; ResourceGroupName = $group; TemplateFile = $templateJson; Mode = 'Incremental' }
    $preview = Get-AzResourceGroupDeploymentWhatIfResult @options -ResultFormat ResourceIdOnly @parameters
    if ($preview.Status -ne 'Succeeded') { throw 'Scoped what-if failed' }
    $changes = @(foreach ($entry in $preview.Changes) {
        if ($entry.ChangeType -eq 'Ignore') { continue }
        $property = $entry.PSObject.Properties['FullyQualifiedResourceId']
        if (!$property) { $property = $entry.PSObject.Properties['ResourceId'] }
        if (!$property -or $property.Value -notmatch '^/subscriptions/') {
            throw 'What-if returned no full Azure resource ID'
        }
        [pscustomobject]@{ ResourceId = [string]$property.Value; ChangeType = $entry.ChangeType }
    })
    $roles = @($changes | Where-Object ResourceId -match $roleIdPattern)
    foreach ($change in $changes) {
        if ($change.ChangeType -in @('Delete', 'Unsupported') -or
            ($change.ResourceId -notin $allowedIds -and $change.ResourceId -notmatch $roleIdPattern)) {
            throw "Unexpected what-if change: $($change.ResourceId) $($change.ChangeType)"
        }
    }
    if ($roles.Count -gt 1) { throw 'Unexpected number of registry role assignments' }
    $changes | Select-Object ResourceId, ChangeType | Out-Host
    if ((Read-Host "Confirm $name matches approved scope, policy and preflight by typing APPROVED") -cne 'APPROVED') {
        throw 'Scoped what-if was not approved'
    }
}

if (!(Test-Path -PathType Container -LiteralPath (Split-Path -Parent $evidencePath))) { throw 'Create the evidence directory first' }
if (Test-Path -LiteralPath $evidencePath) { throw 'Choose a new operator-owned evidence file' }
$keyBytes = [System.Security.Cryptography.RandomNumberGenerator]::GetBytes(32)
try {
    [SecureString]$macKey = ConvertTo-SecureString ([Convert]::ToHexString($keyBytes)) -AsPlainText -Force
    [SecureString]$entraSecret = Read-Host 'Enter the operator-approved Entra Web client credential' -AsSecureString
    $parameters = @{
        location = $location
        registryName = $registry
        workspaceName = $workspace
        environmentName = $environment
        reuseEnvironment = $reuseEnvironment
        appName = $app
        pullIdentityName = $identity
        imageRepositoryAndDigest = $imageRepositoryAndDigest
        tenantId = $tenant
        entraClientId = $client
        tags = $tags
        storeMacKey = $macKey
        entraClientSecret = $entraSecret
        enableExternalIngress = $false
    }
    Confirm-ScopedWhatIf "$deploymentPrefix-closed" $parameters
    $closed = New-AzResourceGroupDeployment -Mode Incremental -Name "$deploymentPrefix-closed" `
        -ResourceGroupName $group -TemplateFile $templateJson @parameters
    if ($closed.ProvisioningState -ne 'Succeeded') { throw 'Closed deployment did not succeed' }
    $out = $closed.Outputs
    $appId = $out.appId.Value
    $publicUrl = $out.publicBaseUrl.Value
    [ordered]@{
        appId = $appId
        publicBaseUrl = $publicUrl
        redirectUri = $out.redirectUri.Value
        pullIdentityId = $out.pullIdentityId.Value
        registryPullAssignmentId = $out.registryPullAssignmentId.Value
        createdEnvironmentId = $out.createdEnvironmentId.Value
        imageRef = $imageRef
        repository = $repo
        registryName = $registry
        subscription = $subscription
    } | ConvertTo-Json | Out-File -LiteralPath $evidencePath -NoClobber
    $out.redirectUri.Value
    $appReadback = az containerapp show --ids $appId `
        --query "{ingress:properties.configuration.ingress,image:properties.template.containers[0].image}" `
        --output json | ConvertFrom-Json
    if ($null -ne $appReadback.ingress -or $appReadback.image -ne $imageRef) {
        throw 'Closed ingress or image readback differs from the reviewed parameters'
    }
    $auth = az rest --method get `
        --url "https://management.azure.com$appId/authConfigs/current?api-version=2025-01-01" `
        --query "properties.{enabled:platform.enabled,httpsOnly:httpSettings.requireHttps,providerEnabled:identityProviders.azureActiveDirectory.enabled,provider:globalValidation.redirectToProvider,action:globalValidation.unauthenticatedClientAction,excludedPaths:globalValidation.excludedPaths,issuer:identityProviders.azureActiveDirectory.registration.openIdIssuer,client:identityProviders.azureActiveDirectory.registration.clientId}" `
        --output json | ConvertFrom-Json
    $auth
    if (!$auth.enabled -or !$auth.httpsOnly -or !$auth.providerEnabled -or $auth.provider -ne 'azureactivedirectory' -or
        $auth.action -ne 'RedirectToLoginPage' -or @($auth.excludedPaths).Count -ne 1 -or
        $auth.excludedPaths[0] -cne '/healthz' -or $auth.client -ne $client -or
        $auth.issuer -ne "https://login.microsoftonline.com/$tenant/v2.0") {
        throw 'Auth readback differs from the approved settings'
    }
    $answer = Read-Host 'After the operator confirms the HTTPS route, Web callback, app role assignment and permission to open ingress, type OPEN'
    if ($answer -cne 'OPEN') { throw 'External ingress was left closed' }
    $parameters.enableExternalIngress = $true
    Confirm-ScopedWhatIf "$deploymentPrefix-open" $parameters
    $opened = New-AzResourceGroupDeployment -Mode Incremental -Name "$deploymentPrefix-open" `
        -ResourceGroupName $group -TemplateFile $templateJson @parameters
    if ($opened.ProvisioningState -ne 'Succeeded') { throw 'External ingress deployment did not succeed' }
} finally {
    [Array]::Clear($keyBytes, 0, $keyBytes.Length)
    Remove-Variable keyBytes,macKey,entraSecret,parameters,closed,opened -ErrorAction SilentlyContinue
}
```

The operator-owned evidence file preserves the six non-secret outputs `appId`, `publicBaseUrl`, `redirectUri`, `pullIdentityId`, `registryPullAssignmentId` and `createdEnvironmentId`, along with the pinned image reference, repository, registry name and subscription for verification and cleanup. If the deployment fails before returning outputs, capture the exact resource IDs from the sandbox's deployment operations and compare with preflight. A transient pull failure after role creation may need time for RBAC propagation. Review exact revision errors, confirm the same approved resource IDs and inputs, and rerun the corresponding phase when authorized. Shared configuration changes require separate operator review.

## 5. Verify hosted setup and rehearse (D5)

From the approved network, verify the app FQDN equals the approved origin, HTTPS succeeds, and the revision points to the pinned image, one replica and expected Entra configuration. Check the registry assignment targets only the newly created identity and the specified registry. Review secret-free console/system metadata in the approved workspace. The health probe is the only anonymous application route. Without a browser session, `/healthz` should return 200, while `/` and `/api/session` lead to sign-in and return no Studio content. Inspect status only, without dumping redirect parameters or headers. Example PowerShell checks:

```powershell
az containerapp show --ids $appId `
    --query "{hostname:properties.configuration.ingress.fqdn,external:properties.configuration.ingress.external,allowInsecure:properties.configuration.ingress.allowInsecure,min:properties.template.scale.minReplicas,max:properties.template.scale.maxReplicas,image:properties.template.containers[0].image,readyRevision:properties.latestReadyRevisionName}"
az containerapp revision list --subscription $subscription --resource-group $group --name $app `
    --query "[?properties.active].{name:name,health:properties.healthState,replicas:properties.replicas}"
az role assignment list --subscription $subscription --scope ($out.registryPullAssignmentId.Value -split '/providers/Microsoft.Authorization/roleAssignments/')[0] `
    --query "[?id=='$($out.registryPullAssignmentId.Value)'].{id:id,role:roleDefinitionName,scope:scope,principal:principalId}"
curl.exe -sS --max-time 15 -o NUL -w "%{http_code}\n" "$publicUrl/healthz"
curl.exe -sS --max-time 15 -o NUL -w "%{http_code}\n" "$publicUrl/"
curl.exe -sS --max-time 15 -o NUL -w "%{http_code}\n" "$publicUrl/api/session"
```

Run the hosted part of the demo in separate approved interactive browser sessions:

1. **Step 2, Analyst.** Build Pricing Review from the palette. Verify the canvas refuses the AI draft link into the saved result.
2. **Step 3, Analyst.** Run the three synthetic cases, inspect the passing evidence and confirm the plain-language summary.
3. **Step 4, Analyst and ReleaseOwner.** Submit as Analyst and verify activation is unavailable. Sign in as ReleaseOwner in a separate session, review the confirmed summary and cases, and activate.
4. **Step 5, Requester and Reviewer.** Submit two synthetic requests. As Reviewer, verify draft labelling and rule results, then approve one and return the other with a reason.
5. **Step 6, Analyst.** Review both run traces, including scripted model status, checks, decisions and audit evidence.

Confirm a signed-in approved test identity can reach only their role's permitted operations and an unassigned test identity is denied at sign-in when the operator has supplied an approved identity for this check. Verify that sign-out returns the browser to gated access. Use synthetic evidence and role names in the report. Leave steps 1 and 7 on local Studio. [Demo script](demo-script.md)

## 6. Teardown

Obtain the operator's authorization and reconcile the identifiers below to the preflight and deployment outputs. Remove only resources demonstrably created for this run, including the exact pull assignment at the approved registry. Skip environment deletion when `createdEnvironmentId` is empty. If other resources now use the dedicated environment, stop and have the operator resolve ownership before removal. Delete the image only after the operator confirms the entire digest/tag set in the dedicated repository belongs to this run. The operator administers the tenant credential and callback according to the approved app registration's ownership.

```powershell
# In a new PowerShell 7.4+ session, authenticate to the approved tenant and set this path.
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$evidencePath = '<existing operator-owned deployment evidence file>'
$owned = Get-Content -LiteralPath $evidencePath -Raw | ConvertFrom-Json
$subscription = $owned.subscription
$registry = $owned.registryName
$repo = $owned.repository
$imageRef = $owned.imageRef
az containerapp delete --ids $owned.appId --yes
az role assignment delete --subscription $subscription --ids $owned.registryPullAssignmentId
az identity delete --ids $owned.pullIdentityId
if ($owned.createdEnvironmentId) {
    az containerapp env delete --ids $owned.createdEnvironmentId --yes
}
$manifest = ($imageRef -split '@', 2)[1]
az acr repository show-tags --subscription $subscription --name $registry --repository $repo --detail `
    --query "[].{tag:name,digest:digest}"
# After reconciling the complete tag list with this run, delete only the owned digest.
az acr repository delete --subscription $subscription --name $registry --image "$repo@$manifest" --yes
```

Re-read the group and registry role assignment metadata to verify the exact app, pull assignment, pull identity and optional dedicated environment are absent, and the existing registry, workspace, and any reused environment are still present. Verify the owned manifest is absent. On the isolated VM, release the Docker login from the approved disposable profile, remove the exact demo image tags when no longer required, and dispose of the temporary checkout, bundle and compiled template according to the transfer and retention instructions. Deployment records and Log Analytics entries follow the operator’s retention policy. Keep the approved readback record with the source SHA, image digest, D4/D5 statuses, and teardown outcome.

The source Mac check covers the static deployment files only. The Linux build and D4, compiled Bicep, Azure readback, and D5 require the authorized VM and sandbox.
