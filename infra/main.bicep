@description('Unique environment name used for resource naming.')
param environmentName string

@description('Primary location for all Azure resources.')
param location string = resourceGroup().location

@description('Chat model deployment name exposed to the application configuration.')
param chatDeploymentName string = 'gpt-4o-mini'

@description('Embedding model deployment name exposed to the application configuration.')
param embeddingDeploymentName string = 'text-embedding-3-small'

@description('Azure AI Search service sku for the POC retrieval index.')
param aiSearchSku string = 'basic'

@description('Azure AI Search index name used by the manual indexing scripts.')
param aiSearchIndexName string = 'pptx-slides'

@description('Azure Files share name mounted into backend and processor container apps.')
param storageShareName string = 'appdata'

@description('Enable Azure AI Foundry project management features on the AI account. The current deployment provisions an Azure OpenAI account for application use, so this remains false.')
param enableFoundryProjectManagement bool = false

@description('Create chat and embedding model deployments during provisioning. Disable this if the selected region or subscription quota does not support the default models.')
param enableAiModelDeployments bool = true

@description('Azure OpenAI model version used for the chat deployment.')
param chatModelVersion string = '2024-07-18'

@description('Capacity for the chat model deployment.')
param chatModelCapacity int = 400

@description('Azure OpenAI model version used for the embedding deployment.')
param embeddingModelVersion string = '1'

@description('Capacity for the embedding model deployment.')
param embeddingModelCapacity int = 100

var normalizedEnv = toLower(replace(environmentName, '_', '-'))
var resourceToken = toLower(uniqueString(subscription().subscriptionId, resourceGroup().id, environmentName))
var backendAppName = take('${normalizedEnv}-backend', 32)
var processorAppName = take('${normalizedEnv}-processor', 32)
var frontendAppName = take('${normalizedEnv}-frontend', 32)
var containerAppsEnvironmentName = take('${normalizedEnv}-env', 32)
var logAnalyticsName = take('${normalizedEnv}-logs', 63)
var appInsightsName = take('${normalizedEnv}-appi', 260)
var storageAccountName = take('st${resourceToken}', 24)
var containerRegistryName = take('acr${resourceToken}', 50)
var aiAccountName = take('${normalizedEnv}-ai', 64)
var aiCustomSubdomain = take(replace('ai${resourceToken}', '-', ''), 64)
var aiSearchServiceName = take('srch${resourceToken}', 60)
var storageMountName = 'appdata'
var commonTags = {
  'azd-env-name': environmentName
  app: 'pptx-rag'
  SecurityControl: 'Ignore'
}
var aiDeployments = enableAiModelDeployments
  ? [
      {
        name: chatDeploymentName
        model: {
          format: 'OpenAI'
          name: chatDeploymentName
          version: chatModelVersion
        }
        sku: {
          name: 'Standard'
          capacity: chatModelCapacity
        }
      }
      {
        name: embeddingDeploymentName
        model: {
          format: 'OpenAI'
          name: embeddingDeploymentName
          version: embeddingModelVersion
        }
        sku: {
          name: 'Standard'
          capacity: embeddingModelCapacity
        }
      }
    ]
  : []

resource logAnalyticsWorkspace 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: logAnalyticsName
  location: location
  tags: commonTags
  properties: {
    sku: {
      name: 'PerGB2018'
    }
    retentionInDays: 30
    publicNetworkAccessForIngestion: 'Enabled'
    publicNetworkAccessForQuery: 'Enabled'
  }
}

resource applicationInsights 'Microsoft.Insights/components@2020-02-02' = {
  name: appInsightsName
  location: location
  kind: 'web'
  tags: commonTags
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: logAnalyticsWorkspace.id
    DisableIpMasking: false
    publicNetworkAccessForIngestion: 'Enabled'
    publicNetworkAccessForQuery: 'Enabled'
  }
}

module storageAccount 'br/public:avm/res/storage/storage-account:0.32.0' = {
  name: 'storageAccountDeployment'
  params: {
    name: storageAccountName
    location: location
    allowBlobPublicAccess: false
    allowSharedKeyAccess: true // Required for Azure Container Apps SMB volume mounts
    networkAcls: {
      defaultAction: 'Allow'
      bypass: 'AzureServices'
    }
    fileServices: {
      shares: [
        {
          name: storageShareName
          accessTier: 'TransactionOptimized'
          enabledProtocols: 'SMB'
          shareQuota: 100
        }
      ]
    }
    publicNetworkAccess: 'Enabled'
    requireInfrastructureEncryption: true
    skuName: 'Standard_LRS'
    supportsHttpsTrafficOnly: true
    tags: commonTags
    enableTelemetry: false
  }
}

resource containerRegistry 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: containerRegistryName
  location: location
  tags: commonTags
  sku: {
    name: 'Basic'
  }
  properties: {
    adminUserEnabled: false
    publicNetworkAccess: 'Enabled'
  }
}

resource backendIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: take('${normalizedEnv}-backend-mi', 128)
  location: location
  tags: commonTags
}

resource processorIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: take('${normalizedEnv}-processor-mi', 128)
  location: location
  tags: commonTags
}

resource frontendIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: take('${normalizedEnv}-frontend-mi', 128)
  location: location
  tags: commonTags
}

resource backendAcrPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(containerRegistry.id, backendIdentity.id, 'AcrPull')
  scope: containerRegistry
  properties: {
    principalId: backendIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d')
  }
}

resource backendOpenAiUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(aiServicesAccountResource.id, backendIdentity.id, 'CognitiveServicesOpenAIUser')
  scope: aiServicesAccountResource
  properties: {
    principalId: backendIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd')
  }
}

resource processorAcrPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(containerRegistry.id, processorIdentity.id, 'AcrPull')
  scope: containerRegistry
  properties: {
    principalId: processorIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d')
  }
}

resource processorOpenAiUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(aiServicesAccountResource.id, processorIdentity.id, 'CognitiveServicesOpenAIUser')
  scope: aiServicesAccountResource
  properties: {
    principalId: processorIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd')
  }
}

resource frontendAcrPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(containerRegistry.id, frontendIdentity.id, 'AcrPull')
  scope: containerRegistry
  properties: {
    principalId: frontendIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d')
  }
}

module containerAppsEnvironment 'br/public:avm/res/app/managed-environment:0.13.0' = {
  name: 'managedEnvironmentDeployment'
  params: {
    name: containerAppsEnvironmentName
    location: location
    appInsightsConnectionString: applicationInsights.properties.ConnectionString
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsWorkspaceResourceId: logAnalyticsWorkspace.id
    }
    publicNetworkAccess: 'Enabled'
    storages: [
      {
        name: storageMountName
        accessMode: 'ReadWrite'
        kind: 'SMB'
        storageAccountName: storageAccount.outputs.name
      }
    ]
    tags: commonTags
    zoneRedundant: false
    enableTelemetry: false
  }
}

resource aiServicesAccountResource 'Microsoft.CognitiveServices/accounts@2024-10-01' = {
  name: aiAccountName
  location: location
  kind: 'OpenAI'
  identity: {
    type: 'SystemAssigned'
  }
  sku: {
    name: 'S0'
  }
  tags: commonTags
  properties: {
    customSubDomainName: aiCustomSubdomain
    disableLocalAuth: false
    publicNetworkAccess: 'Enabled'
  }
}

@batchSize(1)
resource aiModelDeployments 'Microsoft.CognitiveServices/accounts/deployments@2024-10-01' = [for deployment in aiDeployments: {
  parent: aiServicesAccountResource
  name: deployment.name
  sku: deployment.sku
  properties: {
    model: deployment.model
  }
}]

resource aiSearchService 'Microsoft.Search/searchServices@2023-11-01' = {
  name: aiSearchServiceName
  location: location
  sku: {
    name: aiSearchSku
  }
  tags: commonTags
  properties: {
    hostingMode: 'default'
    partitionCount: 1
    publicNetworkAccess: 'enabled'
    replicaCount: 1
    disableLocalAuth: false
  }
}

output AZURE_APP_INSIGHTS_CONNECTION_STRING string = applicationInsights.properties.ConnectionString
output AZURE_BACKEND_APP_NAME string = backendAppName
output AZURE_BACKEND_IDENTITY_CLIENT_ID string = backendIdentity.properties.clientId
output AZURE_BACKEND_IDENTITY_ID string = backendIdentity.id
output AZURE_CONTAINER_APPS_ENVIRONMENT_DEFAULT_DOMAIN string = containerAppsEnvironment.outputs.defaultDomain
output AZURE_CONTAINER_APPS_ENVIRONMENT_NAME string = containerAppsEnvironment.outputs.name
output AZURE_CONTAINER_APPS_STORAGE_NAME string = storageMountName
output AZURE_CONTAINER_REGISTRY_NAME string = containerRegistry.name
output AZURE_FRONTEND_APP_NAME string = frontendAppName
output AZURE_FRONTEND_IDENTITY_ID string = frontendIdentity.id
output AZURE_FRONTEND_URI string = 'https://${frontendAppName}.${containerAppsEnvironment.outputs.defaultDomain}'
output AZURE_AI_FOUNDRY_ACCOUNT_NAME string = aiServicesAccountResource.name
output AZURE_AI_FOUNDRY_PROJECT_MANAGEMENT_ENABLED bool = enableFoundryProjectManagement
output AZURE_AI_MODEL_DEPLOYMENTS_ENABLED bool = enableAiModelDeployments
output AZURE_OPENAI_CHAT_DEPLOYMENT string = chatDeploymentName
output AZURE_OPENAI_EMBEDDING_DEPLOYMENT string = embeddingDeploymentName
output AZURE_PROCESSOR_APP_NAME string = processorAppName
output AZURE_PROCESSOR_IDENTITY_CLIENT_ID string = processorIdentity.properties.clientId
output AZURE_PROCESSOR_IDENTITY_ID string = processorIdentity.id
@secure()
output AZURE_SEARCH_ADMIN_KEY string = aiSearchService.listAdminKeys().primaryKey
output AZURE_SEARCH_INDEX_NAME string = aiSearchIndexName
output AZURE_SEARCH_SERVICE_ENDPOINT string = 'https://${aiSearchService.name}.search.windows.net'
output AZURE_STORAGE_ACCOUNT_NAME string = storageAccount.outputs.name
@secure()
output AZURE_STORAGE_CONNECTION_STRING string = storageAccount.outputs.primaryConnectionString
output AZURE_TENANT_ID string = subscription().tenantId
output AZURE_AI_FOUNDRY_RESOURCE_ENDPOINT string = 'https://${aiCustomSubdomain}.openai.azure.com'
