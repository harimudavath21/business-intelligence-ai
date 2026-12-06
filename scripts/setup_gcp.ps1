param(
    [Parameter(Mandatory = $true)]
    [string]$ProjectId,

    [string]$Region = "us-central1",
    [string]$ApiService = "business-intelligence-api",
    [string]$UiService = "business-intelligence-ui"
)

$ErrorActionPreference = "Stop"

gcloud config set project $ProjectId
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com sqladmin.googleapis.com

$repo = "business-intelligence"
gcloud artifacts repositories describe $repo --location=$Region 2>$null
if ($LASTEXITCODE -ne 0) {
    gcloud artifacts repositories create $repo --repository-format=docker --location=$Region
}

$requiredSecrets = @(
    "JWT_SECRET_KEY",
    "COOKIE_PASSWORD",
    "POSTGRES_PASSWORD",
    "SMTP_PASSWORD",
    "SMS_API_KEY",
    "WHATSAPP_API_TOKEN"
)

foreach ($secret in $requiredSecrets) {
    gcloud secrets describe $secret 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Required secret is missing: $secret"
        Write-Host "Create it in Google Secret Manager before deploying:"
        Write-Host "  echo VALUE | gcloud secrets create $secret --data-file=-"
    }
}

gcloud builds submit --config=cloudbuild.yaml --substitutions="_REGION=$Region,_API_SERVICE=$ApiService,_UI_SERVICE=$UiService"
