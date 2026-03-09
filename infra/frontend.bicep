@description('Unique environment name used for resource naming.')
param environmentName string

@description('Primary location for all resources.')
param location string

param appName string
param containerRegistryName string
param containerAppsEnvironmentName string
param containerAppsDefaultDomain string
param backendAppName string
param imageName string
param identityId string

resource containerRegistry 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: containerRegistryName
}

resource containerAppsEnvironment 'Microsoft.App/managedEnvironments@2025-02-02-preview' existing = {
  name: containerAppsEnvironmentName
}

module frontend 'br/public:avm/res/app/container-app:0.20.0' = {
  name: 'frontendDeployment'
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
            name: 'API_UPSTREAM'
            value: 'http://${backendAppName}'
          }
        ]
        probes: [
          {
            type: 'Liveness'
            httpGet: {
              path: '/'
              port: 80
            }
            initialDelaySeconds: 10
            periodSeconds: 20
          }
          {
            type: 'Readiness'
            httpGet: {
              path: '/'
              port: 80
            }
            initialDelaySeconds: 5
            periodSeconds: 10
          }
        ]
        resources: {
          cpu: json('0.25')
          memory: '0.5Gi'
        }
      }
    ]
    enableTelemetry: false
    environmentResourceId: containerAppsEnvironment.id
    ingressAllowInsecure: false
    ingressExternal: true
    ingressTargetPort: 80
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
      'azd-service-name': 'frontend'
      SecurityControl: 'Ignore'
    }
  }
}

output SERVICE_FRONTEND_URI string = 'https://${frontend.outputs.fqdn}'
