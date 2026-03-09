@description('Unique environment name used for resource naming.')
param environmentName string

@description('Primary location for all resources.')
param location string

param appName string
param containerRegistryName string
param containerAppsEnvironmentName string
param storageMountName string
param imageName string
param identityId string
param identityClientId string
param appInsightsConnectionString string
param aiFoundryEndpoint string
param chatDeploymentName string
param tenantId string

resource containerRegistry 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: containerRegistryName
}

resource containerAppsEnvironment 'Microsoft.App/managedEnvironments@2025-02-02-preview' existing = {
  name: containerAppsEnvironmentName
}

module processor 'br/public:avm/res/app/container-app:0.20.0' = {
  name: 'processorDeployment'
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
            name: 'PROCESSOR_HOST'
            value: '0.0.0.0'
          }
          {
            name: 'PROCESSOR_PORT'
            value: '8001'
          }
          {
            name: 'WORK_ROOT'
            value: '/workspace/data'
          }
          {
            name: 'LOG_LEVEL'
            value: 'INFO'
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
        ]
        probes: [
          {
            type: 'Liveness'
            httpGet: {
              path: '/health'
              port: 8001
            }
            initialDelaySeconds: 20
            periodSeconds: 20
          }
          {
            type: 'Readiness'
            httpGet: {
              path: '/health'
              port: 8001
            }
            initialDelaySeconds: 10
            periodSeconds: 10
          }
        ]
        resources: {
          cpu: json('1.0')
          memory: '2.0Gi'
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
    ingressExternal: false
    ingressTargetPort: 8001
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
      maxReplicas: 2
    }
    tags: {
      'azd-env-name': environmentName
      'azd-service-name': 'processor'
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

output SERVICE_PROCESSOR_URI string = 'https://${processor.outputs.fqdn}'
