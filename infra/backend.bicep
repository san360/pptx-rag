@description('Unique environment name used for resource naming.')
param environmentName string

@description('Primary location for all resources.')
param location string

param appName string
param containerRegistryName string
param containerAppsEnvironmentName string
param containerAppsDefaultDomain string
param storageMountName string
param imageName string
param identityId string
param identityClientId string
param appInsightsConnectionString string
param aiFoundryEndpoint string
param chatDeploymentName string
param embeddingDeploymentName string
param searchServiceEndpoint string
@secure()
param searchAdminKey string
param searchIndexName string
param tenantId string
param processorAppName string

resource containerRegistry 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: containerRegistryName
}

resource containerAppsEnvironment 'Microsoft.App/managedEnvironments@2025-02-02-preview' existing = {
  name: containerAppsEnvironmentName
}

module backend 'br/public:avm/res/app/container-app:0.20.0' = {
  name: 'backendDeployment'
  params: {
    name: appName
    location: location
    activeRevisionsMode: 'Single'
    containers: [
      {
        name: 'main'
        image: imageName
        env: [
          {
            name: 'BACKEND_HOST'
            value: '0.0.0.0'
          }
          {
            name: 'BACKEND_PORT'
            value: '8000'
          }
          {
            name: 'DATA_ROOT'
            value: '/workspace/data'
          }
          {
            name: 'PROCESSOR_URL'
            value: 'https://${processorAppName}.${containerAppsDefaultDomain}'
          }
          {
            name: 'APPLICATIONINSIGHTS_CONNECTION_STRING'
            value: appInsightsConnectionString
          }
          {
            name: 'AZURE_TENANT_ID'
            value: tenantId
          }
          {
            name: 'AZURE_CLIENT_ID'
            value: identityClientId
          }
          {
            name: 'AZURE_AI_FOUNDRY_RESOURCE_ENDPOINT'
            value: aiFoundryEndpoint
          }
          {
            name: 'AZURE_OPENAI_CHAT_DEPLOYMENT'
            value: chatDeploymentName
          }
          {
            name: 'AZURE_OPENAI_EMBEDDING_DEPLOYMENT'
            value: embeddingDeploymentName
          }
          {
            name: 'AZURE_SEARCH_SERVICE_ENDPOINT'
            value: searchServiceEndpoint
          }
          {
            name: 'AZURE_SEARCH_ADMIN_KEY'
            secretRef: 'azure-search-admin-key'
          }
          {
            name: 'AZURE_SEARCH_INDEX_NAME'
            value: searchIndexName
          }
        ]
        probes: [
          {
            type: 'Liveness'
            httpGet: {
              path: '/health'
              port: 8000
            }
            initialDelaySeconds: 15
            periodSeconds: 20
          }
          {
            type: 'Readiness'
            httpGet: {
              path: '/health'
              port: 8000
            }
            initialDelaySeconds: 5
            periodSeconds: 10
          }
        ]
        resources: {
          cpu: json('0.5')
          memory: '1.0Gi'
        }
        volumeMounts: [
          {
            mountPath: '/workspace/data'
            volumeName: 'project-data'
          }
        ]
      }
    ]
    enableTelemetry: false
    environmentResourceId: containerAppsEnvironment.id
    ingressAllowInsecure: false
    ingressExternal: true
    ingressTargetPort: 8000
    ingressTransport: 'auto'
    managedIdentities: {
      userAssignedResourceIds: [
        identityId
      ]
    }
    registries: [
      {
        server: containerRegistry.properties.loginServer
        identity: identityId
      }
    ]
    scaleSettings: {
      minReplicas: 1
      maxReplicas: 3
    }
    secrets: [
      {
        name: 'azure-search-admin-key'
        value: searchAdminKey
      }
    ]
    tags: {
      'azd-env-name': environmentName
      'azd-service-name': 'backend'
      SecurityControl: 'Ignore'
    }
    volumes: [
      {
        name: 'project-data'
        storageType: 'AzureFile'
        storageName: storageMountName
      }
    ]
  }
}

output SERVICE_BACKEND_URI string = 'https://${backend.outputs.fqdn}'
