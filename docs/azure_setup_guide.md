# Azure Setup Guide

## Prerequisites

Install Azure CLI

    Windows: winget install Microsoft.AzureCLI
    macOS: brew install azure-cli
    Linux: curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash

Install Terraform

    Windows: winget install Hashicorp.Terraform
    macOS: brew install terraform

Install Python 3.11

    winget install Python.Python.3.11

## Step 1 Create Azure Account

1. Go to https://azure.microsoft.com/free
2. Sign up with credit card — no charge during free tier
3. You get 200 USD credit for 30 days

## Step 2 Login to Azure

    az login

    az account list --output table

    az account set --subscription YOUR_SUBSCRIPTION_ID

    az account show --output table

## Step 3 Create Service Principal

    az ad sp create-for-rbac \
      --name sp-spotify-intelligence \
      --role Contributor \
      --scopes /subscriptions/YOUR_SUBSCRIPTION_ID \
      --output json

Save the output. You will need appId, password, and tenant values.

## Step 4 Create Terraform Variables File

Create infrastructure/terraform/terraform.tfvars with these values.
Do not commit this file. It is in .gitignore.

    subscription_id    = your-subscription-id
    client_id          = appId from service principal
    client_secret      = password from service principal
    tenant_id          = tenant from service principal
    sql_admin_password = YourSecurePassword123
    location           = westus

## Step 5 Provision Azure Infrastructure

    cd infrastructure/terraform
    terraform init
    terraform plan
    terraform apply -auto-approve

Takes about 8 minutes. Creates:
- Resource Group rg-spotify-intelligence
- ADLS Gen2 with bronze silver gold containers
- Azure Synapse workspace and Dedicated SQL Pool DW100c
- Azure Data Factory
- Synapse Spark Pool

Outputs to note:
    adls_account_name    = spotifydl001
    synapse_workspace    = spotify-synapse-ws
    synapse_sql_endpoint = spotify-synapse-ws.sql.azuresynapse.net
    adf_name             = spotify-adf-gg14

## Step 6 Deploy Gold Schema to Synapse

    sqlcmd -S spotify-synapse-ws.sql.azuresynapse.net
           -d SpotifyDedicatedPool
           -U sqladminuser
           -P YourSecurePassword123
           -i synapse/sql/schemas/01_gold_schema.sql
           -I

    sqlcmd -S spotify-synapse-ws.sql.azuresynapse.net
           -d SpotifyDedicatedPool
           -U sqladminuser
           -P YourSecurePassword123
           -i synapse/sql/schemas/02_stage_schema.sql
           -I
## Step 7 Grant Permissions

Grant Synapse access to ADLS

    SYNAPSE_PID = output of:
    az synapse workspace show \
      --name spotify-synapse-ws \
      --resource-group rg-spotify-intelligence \
      --query identity.principalId \
      --output tsv

    az role assignment create \
      --assignee SYNAPSE_PID \
      --role Storage Blob Data Contributor \
      --scope /subscriptions/YOUR_SUB/resourceGroups/rg-spotify-intelligence/providers/Microsoft.Storage/storageAccounts/spotifydl001

Grant ADF access to Synapse

    ADF_PID = output of:
    az datafactory show \
      --name spotify-adf-gg14 \
      --resource-group rg-spotify-intelligence \
      --query identity.principalId \
      --output tsv

    az synapse role assignment create \
      --workspace-name spotify-synapse-ws \
      --role Synapse Administrator \
      --assignee ADF_PID

Grant your user account Synapse Administrator

    YOUR_OID = output of:
    az ad signed-in-user show --query id --output tsv

    az synapse role assignment create \
      --workspace-name spotify-synapse-ws \
      --role Synapse Administrator \
      --assignee YOUR_OID

## Step 8 Upload Bronze Data to ADLS

    python data-generator/generate_synthetic_data.py

    python scripts/upload_to_adls.py

## Step 9 Set Up ADF Pipeline

Open ADF Studio at https://adf.azure.com

Create Linked Services
1. ADLS Gen2 using Account Key pointing to spotifydl001
2. Synapse SQL using SQL auth pointing to spotify-synapse-ws.sql.azuresynapse.net
3. Synapse Compute using Service Principal auth for Spark notebooks

Create Pipeline pl_bronze_to_gold with these activities
1. Notebook activity running nb_bronze_to_silver on SpotifyPool
2. Five Copy activities moving Silver Parquet to Stage tables
3. Script activity running 04_stage_to_gold.sql

Schedule
- Daily trigger at 06:00 UTC
- Retry 2 attempts with 5 minute delay
## Cost Management

| Service       | Config                | Estimated Cost  |
|---|---|---|
| Synapse DW100c | Pause when not in use | 5 USD per day active |
| ADLS Gen2     | 50GB data             | 1 USD per month |
| ADF           | 30 pipeline runs      | 0.50 USD per month |
| Spark Pool    | Auto-pause 15 min     | Pay per run |

Always pause Synapse pool when not testing

    az synapse sql pool pause \
      --name SpotifyDedicatedPool \
      --workspace-name spotify-synapse-ws \
      --resource-group rg-spotify-intelligence

Resume when needed

    az synapse sql pool resume \
      --name SpotifyDedicatedPool \
      --workspace-name spotify-synapse-ws \
      --resource-group rg-spotify-intelligence

## Troubleshooting

Synapse region not available
    Try regions in this order: westus, uksouth, northeurope, canadacentral

ADF notebook activity stuck in queued state
    Check Spark pool vcore quota — max 12 for free tier
    Cancel stuck sessions in Synapse Studio Monitor tab
    Reduce executor count in notebook activity settings

COPY INTO type mismatch error
    Ensure Parquet files use string not timestamp for date columns
    Use stage tables as intermediary before Gold load

Service principal missing permissions
    az role assignment create \
      --assignee YOUR_SP_CLIENT_ID \
      --role Owner \
      --scope /subscriptions/YOUR_SUBSCRIPTION_ID

      