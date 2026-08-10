// Bicep infrastructure deployment template for future reproducibility.
// WARNING: Do NOT execute automatically.

targetScope = 'resourceGroup'

param location string = 'eastus2'
param environmentName string = 'ai-sre'

// Azure Event Hubs Namespace & Hub
resource eventHubNamespace 'Microsoft.EventHub/namespaces@2021-11-01' = {
  name: 'ai-sre-events'
  location: location
  sku: {
    name: 'Standard'
    tier: 'Standard'
    capacity: 1
  }
}

resource eventHubTelemetry 'Microsoft.EventHub/namespaces/eventhubs@2021-11-01' = {
  parent: eventHubNamespace
  name: 'telemetry'
  properties: {
    messageRetentionInDays: 1
    partitionCount: 2
  }
}

// Log Analytics Workspace
resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2021-06-01' = {
  name: 'ai-sre-logs'
  location: location
  properties: {
    sku: {
      name: 'PerGB2018'
    }
    retentionInDays: 30
  }
}

// Application Insights
resource appInsights 'Microsoft.Insights/components@2020-02-02' = {
  name: 'ai-sre-appinsights'
  location: location
  kind: 'web'
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: logAnalytics.id
  }
}

// Azure Service Bus Namespace & Queues
resource serviceBusNamespace 'Microsoft.ServiceBus/namespaces@2021-11-01' = {
  name: 'ai-sre-bus'
  location: location
  sku: {
    name: 'Standard'
    tier: 'Standard'
  }
}

resource incidentsQueue 'Microsoft.ServiceBus/namespaces/queues@2021-11-01' = {
  parent: serviceBusNamespace
  name: 'incidents'
}

resource approvalsQueue 'Microsoft.ServiceBus/namespaces/queues@2021-11-01' = {
  parent: serviceBusNamespace
  name: 'approvals'
}

output logAnalyticsId string = logAnalytics.id
output appInsightsConnectionString string = appInsights.properties.ConnectionString
