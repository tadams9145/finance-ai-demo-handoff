"""Static deployment contract checks. D4 and D5 require the operator's Linux sandbox."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_image_builds_locked_assets_and_runs_only_hosted_studio_as_non_root():
    dockerfile = (ROOT / "Dockerfile").read_text()
    runtime = dockerfile.split(" AS runtime", 1)[1]
    assert "npm ci" in dockerfile
    assert "npm run build" in dockerfile
    assert "uv export --locked" in dockerfile
    assert "uv build --wheel" in dockerfile
    assert "USER 10001:10001" in runtime
    assert 'CMD ["python", "-m", "studio_lab.hosted"]' in runtime
    assert "STUDIO_SIGN_IN_MODE=entra" in runtime
    assert "EVA_STORE_MAC_KEY" not in runtime
    assert "build_api_docs.py" in dockerfile
    assert "/studio-ui/dist/api-docs" in runtime
    assert "rm packages/eva-workflow-dev/src/studio_lab/server.py" in dockerfile
    assert "STUDIO_UI_DIRECTORY=/app/studio-ui/dist" in runtime
    assert "studio_lab.server" not in runtime
    assert "/apps/" not in runtime


def test_container_auth_is_single_tenant_and_registry_pull_stays_on_registry():
    template = (ROOT / "deploy/main.bicep").read_text()
    assert "@secure()\nparam storeMacKey string\n" in template
    assert "@secure()\nparam entraClientSecret string\n" in template
    assert "scope: registry" in template
    assert "minReplicas: 1" in template
    assert "maxReplicas: 1" in template
    assert "{ name: 'Host', value: publicHost }" in template
    assert template.count("httpGet: healthRequest") == 3
    assert "allowInsecure: false" in template
    assert (
        "... (enableExternalIngress ? {\n        ingress: {\n          external: true" in template
    )
    assert "} : {})" in template
    assert "requireAuthentication" not in template
    assert "periodSeconds: 12, failureThreshold: 10" in template
    assert "unauthenticatedClientAction: 'RedirectToLoginPage'" in template
    assert "excludedPaths: [\n        '/healthz'\n      ]" in template
    assert "https://login.microsoftonline.com/${tenantId}/v2.0" in template
    assert "allowedApplications" not in template
    assert "workspace.listKeys().primarySharedKey" in template
    assert "destination: 'log-analytics'" in template
    assert "Microsoft.Insights/diagnosticSettings" not in template
    assert "${registry.properties.loginServer}/${imageRepositoryAndDigest}" in template
    assert "reference(" not in template


def test_context_uses_a_source_allowlist():
    ignore = (ROOT / ".dockerignore").read_text().splitlines()
    assert ignore[0] == "**"
    assert "!studio_lab/**/*.py" in ignore
    assert "!packages/eva-workflow-sdk/src/eva_workflow_sdk/templates/**/*.json" in ignore
    assert "!studio-ui/src/**/*.tsx" in ignore
    for excluded in (
        "!apps",
        "!packages",
        "!scripts",
        "!studio_lab",
        "!studio-ui",
        "!studio-ui/src",
    ):
        assert excluded not in ignore
    assert "**/.npmrc" in ignore
    assert "**/.dockerignore" in ignore
    assert "!apps/finance-review-desk/backend/**" not in ignore
    assert "**/.env*" in ignore
    assert "**/*.pem" in ignore
    assert "**/*.py[cod]" in ignore


def test_vm_handoff_checks_real_host_and_requires_closed_auth_readback_before_opening():
    runbook = (ROOT / "docs/windows-vm-handoff.md").read_text()
    assert "git bundle verify" in runbook
    assert "Get-FileHash -Algorithm SHA256" in runbook
    assert "--publish 127.0.0.1:18080:8080" in runbook
    assert runbook.count("--header 'Host: localhost'") == 2
    assert "--env STUDIO_SIGN_IN_MODE=local" in runbook
    assert "storeMacKey = $macKey" in runbook
    assert "entraClientSecret = $entraSecret" in runbook
    assert "FullyQualifiedResourceId" in runbook
    assert "What-if returned no full Azure resource ID" in runbook
    assert "-ResultFormat ResourceIdOnly" in runbook
    assert "configuration.ingress" in runbook
    assert "$null -ne $appReadback.ingress" in runbook
    assert runbook.count("requireAuthentication") == 0
    assert "Out-File -LiteralPath $evidencePath -NoClobber" in runbook
    assert runbook.index("enableExternalIngress = $false") < runbook.index("$auth = az rest")
    assert runbook.index("$auth = az rest") < runbook.index("enableExternalIngress = $true")
    assert "az group delete" not in runbook
