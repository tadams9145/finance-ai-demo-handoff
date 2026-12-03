targetScope = 'resourceGroup'

param location string
param registryName string
param workspaceName string
param environmentName string
param reuseEnvironment bool
param appName string
param pullIdentityName string
param imageRepositoryAndDigest string
param tenantId string
param entraClientId string
param tags object
param enableExternalIngress bool = false

@secure()
param storeMacKey string

@secure()
param entraClientSecret string

resource registry 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: registryName
}

resource workspace 'Microsoft.OperationalInsights/workspaces@2023-09-01' existing = {
  name: workspaceName
}

resource newEnvironment 'Microsoft.App/managedEnvironments@2025-01-01' = if (!reuseEnvironment) {
  name: environmentName
  location: location
  tags: tags
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: workspace.properties.customerId
        sharedKey: reuseEnvironment ? '' : workspace.listKeys().primarySharedKey
      }
    }
  }
}

resource existingEnvironment 'Microsoft.App/managedEnvironments@2025-01-01' existing = {
  name: environmentName
}

resource pullIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: pullIdentityName
  location: location
  tags: tags
}

var acrPullRoleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d')
resource registryPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(registry.id, pullIdentity.id, acrPullRoleId)
  scope: registry
  properties: {
    principalId: pullIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: acrPullRoleId
  }
}

var environmentId = reuseEnvironment ? existingEnvironment.id : newEnvironment.id
var environmentDomain = reuseEnvironment ? existingEnvironment.properties.defaultDomain : newEnvironment!.properties.defaultDomain
var publicHost = '${appName}.${environmentDomain}'
var baseUrl = 'https://${publicHost}'
var healthRequest = {
  path: '/healthz'
  port: 8080
  httpHeaders: [
    { name: 'Host', value: publicHost }
  ]
}

resource app 'Microsoft.App/containerApps@2025-01-01' = {
  name: appName
  location: location
  tags: tags
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${pullIdentity.id}': {}
    }
  }
  properties: {
    environmentId: environmentId
    configuration: {
      activeRevisionsMode: 'Single'
      identitySettings: [
        { identity: pullIdentity.id, lifecycle: 'None' }
      ]
      ... (enableExternalIngress ? {
        ingress: {
          external: true
          targetPort: 8080
          transport: 'http'
          allowInsecure: false
        }
      } : {})
      registries: [
        {
          server: registry.properties.loginServer
          identity: pullIdentity.id
        }
      ]
      secrets: [
        { name: 'store-mac-key', value: storeMacKey }
        { name: 'entra-client-secret', value: entraClientSecret }
      ]
    }
    template: {
      containers: [
        {
          name: 'studio'
          image: '${registry.properties.loginServer}/${imageRepositoryAndDigest}'
          resources: {
            cpu: json('0.5')
            memory: '1Gi'
          }
          env: [
            { name: 'STUDIO_ALLOWED_HOSTS', value: publicHost }
            { name: 'STUDIO_PUBLIC_BASE_URL', value: baseUrl }
            { name: 'EVA_STORE_MAC_KEY', secretRef: 'store-mac-key' }
          ]
          probes: [
            { type: 'Startup', httpGet: healthRequest, periodSeconds: 12, failureThreshold: 10 }
            { type: 'Readiness', httpGet: healthRequest, periodSeconds: 5 }
            { type: 'Liveness', httpGet: healthRequest, periodSeconds: 10 }
          ]
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 1
      }
    }
  }
  dependsOn: [
    registryPull
  ]
}

resource auth 'Microsoft.App/containerApps/authConfigs@2025-01-01' = {
  parent: app
  name: 'current'
  properties: {
    platform: {
      enabled: true
    }
    globalValidation: {
      unauthenticatedClientAction: 'RedirectToLoginPage'
      redirectToProvider: 'azureactivedirectory'
      excludedPaths: [
        '/healthz'
      ]
    }
    httpSettings: {
      requireHttps: true
    }
    identityProviders: {
      azureActiveDirectory: {
        enabled: true
        registration: {
          clientId: entraClientId
          clientSecretSettingName: 'entra-client-secret'
          openIdIssuer: 'https://login.microsoftonline.com/${tenantId}/v2.0'
        }
        validation: {
          allowedAudiences: [
            entraClientId
          ]
        }
      }
    }
  }
}

output publicBaseUrl string = baseUrl
output redirectUri string = '${baseUrl}/.auth/login/aad/callback'
output appId string = app.id
output pullIdentityId string = pullIdentity.id
output registryPullAssignmentId string = registryPull.id
output createdEnvironmentId string = reuseEnvironment ? '' : newEnvironment.id
