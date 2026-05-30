terraform {
  required_version = ">= 1.5"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.85"
    }
  }
}

provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
  client_id       = var.client_id
  client_secret   = var.client_secret
  tenant_id       = var.tenant_id
}

variable "subscription_id"    {}
variable "client_id"          {}
variable "client_secret"      { sensitive = true }
variable "tenant_id"          {}
variable "sql_admin_password" { sensitive = true }
variable "location"           { default = "westus" }

locals {
  tags = {
    Project   = "SpotifyIntelligencePlatform"
    ManagedBy = "Terraform"
  }
}

# Reference existing storage account
data "azurerm_storage_account" "datalake" {
  name                = "spotifydl001"
  resource_group_name = "rg-spotify-intelligence"
}

# Synapse Workspace — filesystem ID built from storage account ID
resource "azurerm_synapse_workspace" "main" {
  name                                 = "spotify-synapse-ws"
  resource_group_name                  = "rg-spotify-intelligence"
  location                             = var.location
  storage_data_lake_gen2_filesystem_id = "https://spotifydl001.dfs.core.windows.net/gold"
  sql_administrator_login              = "sqladminuser"
  sql_administrator_login_password     = var.sql_admin_password
  managed_virtual_network_enabled      = false
  identity { type = "SystemAssigned" }
  tags = local.tags
}

resource "azurerm_synapse_firewall_rule" "allow_azure" {
  name                 = "AllowAllWindowsAzureIps"
  synapse_workspace_id = azurerm_synapse_workspace.main.id
  start_ip_address     = "0.0.0.0"
  end_ip_address       = "0.0.0.0"
}

resource "azurerm_synapse_firewall_rule" "allow_all" {
  name                 = "AllowAll"
  synapse_workspace_id = azurerm_synapse_workspace.main.id
  start_ip_address     = "0.0.0.0"
  end_ip_address       = "255.255.255.255"
}

# Synapse Dedicated SQL Pool
resource "azurerm_synapse_sql_pool" "dedicated" {
  name                 = "SpotifyDedicatedPool"
  synapse_workspace_id = azurerm_synapse_workspace.main.id
  sku_name             = "DW100c"
  create_mode          = "Default"
  tags                 = local.tags
}

# Outputs
output "synapse_workspace"    { value = azurerm_synapse_workspace.main.name }
output "synapse_sql_endpoint" { value = azurerm_synapse_workspace.main.connectivity_endpoints["sql"] }
output "sql_pool"             { value = azurerm_synapse_sql_pool.dedicated.name }