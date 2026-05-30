\---



\## Step 6 — Deploy Gold Schema to Synapse



```bash

sqlcmd \\

&#x20; -S spotify-synapse-ws.sql.azuresynapse.net \\

&#x20; -d SpotifyDedicatedPool \\

&#x20; -U sqladminuser \\

&#x20; -P YourSecurePassword123! \\

&#x20; -i synapse/sql/schemas/01\_gold\_schema.sql \\

&#x20; -I



sqlcmd \\

&#x20; -S spotify-synapse-ws.sql.azuresynapse.net \\

&#x20; -d SpotifyDedicatedPool \\

&#x20; -U sqladminuser \\

&#x20; -P YourSecurePassword123! \\

&#x20; -i synapse/sql/schemas/02\_stage\_schema.sql \\

&#x20; -I

```



\---



\## Step 7 — Grant Permissions



\### Synapse managed identity → ADLS

```bash

SYNAPSE\_PID=$(az synapse workspace show \\

&#x20; --name spotify-synapse-ws \\

&#x20; --resource-group rg-spotify-intelligence \\

&#x20; --query identity.principalId \\

&#x20; --output tsv)



az role assignment create \\

&#x20; --assignee $SYNAPSE\_PID \\

&#x20; --role "Storage Blob Data Contributor" \\

&#x20; --scope "/subscriptions/YOUR\_SUB\_ID/resourceGroups/rg-spotify-intelligence/providers/Microsoft.Storage/storageAccounts/spotifydl001"

```



\### ADF managed identity → Synapse

```bash

ADF\_PID=$(az datafactory show \\

&#x20; --name spotify-adf-gg14 \\

&#x20; --resource-group rg-spotify-intelligence \\

&#x20; --query identity.principalId \\

&#x20; --output tsv)



az synapse role assignment create \\

&#x20; --workspace-name spotify-synapse-ws \\

&#x20; --role "Synapse Administrator" \\

&#x20; --assignee $ADF\_PID

```



\### Your user → Synapse Administrator

```bash

YOUR\_OID=$(az ad signed-in-user show --query id --output tsv)



az synapse role assignment create \\

&#x20; --workspace-name spotify-synapse-ws \\

&#x20; --role "Synapse Administrator" \\

&#x20; --assignee $YOUR\_OID

```



\---



\## Step 8 — Upload Bronze Data to ADLS



```bash

\# Generate synthetic data first

python data-generator/generate\_synthetic\_data.py



\# Upload to ADLS Bronze layer

python scripts/upload\_to\_adls.py

```



\---



\## Step 9 — Set Up ADF Pipeline



In ADF Studio (https://adf.azure.com):



\### Create Linked Services

1\. \*\*ADLS Gen2\*\* — Account Key auth → `spotifydl001`

2\. \*\*Synapse SQL\*\* — SQL auth → `spotify-synapse-ws.sql.azuresynapse.net`

3\. \*\*Synapse Compute\*\* — Service Principal auth → for Spark notebooks



\### Create Pipeline `pl\_bronze\_to\_gold`

1\. \*\*Notebook activity\*\* → `nb\_bronze\_to\_silver` on `SpotifyPool`

2\. \*\*Copy activities\*\* (5×) → Silver Parquet → Stage tables

3\. \*\*Script activity\*\* → `04\_stage\_to\_gold.sql`



\### Schedule

\- Trigger: Daily at 06:00 UTC

\- Retry: 2 attempts, 5 min delay



\---



\## Step 10 — Add Azure OpenAI (Optional)



```bash

\# Deploy Azure OpenAI resource

az cognitiveservices account create \\

&#x20; --name oai-spotify \\

&#x20; --resource-group rg-spotify-intelligence \\

&#x20; --kind OpenAI \\

&#x20; --sku S0 \\

&#x20; --location eastus



\# Deploy GPT-4o model

az cognitiveservices account deployment create \\

&#x20; --name oai-spotify \\

&#x20; --resource-group rg-spotify-intelligence \\

&#x20; --deployment-name gpt-4o \\

&#x20; --model-name gpt-4o \\

&#x20; --model-version "2024-05-13" \\

&#x20; --model-format OpenAI \\

&#x20; --sku-capacity 10 \\

&#x20; --sku-name Standard

```



Update `.env`:

AZURE\_OPENAI\_ENDPOINT=https://oai-spotify.openai.azure.com/

AZURE\_OPENAI\_API\_KEY=your-key-here

AZURE\_OPENAI\_DEPLOYMENT=gpt-4o

\---



\## Cost Management



| Service | Config | Est. Cost |

|---|---|---|

| Synapse DW100c | Pause when not in use | \~$5/day active |

| ADLS Gen2 | \~50GB data | \~$1/month |

| ADF | \~30 pipeline runs | \~$0.50/month |

| Spark Pool | Auto-pause 15 min | Pay per run |

| Azure OpenAI | \~100 calls/day | \~$3-10/month |



\*\*Always pause Synapse pool when not testing:\*\*

```bash

az synapse sql pool pause \\

&#x20; --name SpotifyDedicatedPool \\

&#x20; --workspace-name spotify-synapse-ws \\

&#x20; --resource-group rg-spotify-intelligence

```



\*\*Resume when needed:\*\*

```bash

az synapse sql pool resume \\

&#x20; --name SpotifyDedicatedPool \\

&#x20; --workspace-name spotify-synapse-ws \\

&#x20; --resource-group rg-spotify-intelligence

```



\---



\## Troubleshooting



\### Synapse region not available

Try these regions in order: `westus`, `uksouth`, `northeurope`, `canadacentral`



\### ADF notebook activity queued forever

\- Check Spark pool vcore quota (max 12 for free tier)

\- Cancel stuck sessions in Synapse Studio → Monitor → Apache Spark applications

\- Reduce executor count in notebook activity settings



\### COPY INTO type mismatch

\- Ensure Parquet files use `string` not `timestamp` for date columns

\- Use stage tables as intermediary before Gold load



\### Service principal permissions

```bash

\# Grant Owner role if Contributor isn't enough

az role assignment create \\

&#x20; --assignee "YOUR\_SP\_CLIENT\_ID" \\

&#x20; --role "Owner" \\

&#x20; --scope "/subscriptions/YOUR\_SUBSCRIPTION\_ID"

```



