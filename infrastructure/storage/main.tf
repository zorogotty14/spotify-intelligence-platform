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
variable "location"           { default = "westus" }

locals {
  tags = {
    Project   = "SpotifyIntelligencePlatform"
    ManagedBy = "Terraform"
  }
}

# Resource Group
resource "azurerm_resource_group" "main" {
  name     = "rg-spotify-intelligence"
  location = var.location
  tags     = local.tags
}

# ADLS Gen2
resource "azurerm_storage_account" "datalake" {
  name                     = "spotifydl001"
  resource_group_name      = azurerm_resource_group.main.name
  location                 = azurerm_resource_group.main.location
  account_tier             = "Standard"
  account_replication_type = "LRS"
  account_kind             = "StorageV2"
  is_hns_enabled           = true
  tags                     = local.tags
}

resource "azurerm_storage_data_lake_gen2_filesystem" "bronze" {
  name               = "bronze"
  storage_account_id = azurerm_storage_account.datalake.id
}

resource "azurerm_storage_data_lake_gen2_filesystem" "silver" {
  name               = "silver"
  storage_account_id = azurerm_storage_account.datalake.id
}

resource "azurerm_storage_data_lake_gen2_filesystem" "gold" {
  name               = "gold"
  storage_account_id = azurerm_storage_account.datalake.id
}

# Azure Data Factory
resource "azurerm_data_factory" "main" {
  name                = "spotify-adf-gg14"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  identity { type = "SystemAssigned" }
  tags = local.tags
}

resource "azurerm_role_assignment" "adf_storage" {
  scope                = azurerm_storage_account.datalake.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_data_factory.main.identity[0].principal_id
  depends_on           = [azurerm_data_factory.main]
}

# Outputs
output "resource_group"    { value = azurerm_resource_group.main.name }
output "adls_account_name" { value = azurerm_storage_account.datalake.name }
output "adls_bronze_id"    { value = azurerm_storage_data_lake_gen2_filesystem.bronze.id }
output "adls_silver_id"    { value = azurerm_storage_data_lake_gen2_filesystem.silver.id }
output "adls_gold_id"      { value = azurerm_storage_data_lake_gen2_filesystem.gold.id }
output "adf_name"          { value = azurerm_data_factory.main.name }