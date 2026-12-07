param(
    [Parameter(Mandatory = $true)]
    [string]$ProjectId,

    [string]$Region = "us-central1",
    [string]$ApiService = "business-intelligence-api",
    [string]$UiService = "business-intelligence-ui",

    [Parameter(Mandatory = $true)]
    [string]$CloudSqlConnectionName,

    [Parameter(Mandatory = $true)]
    [string]$PostgresDb,

    [Parameter(Mandatory = $true)]
    [string]$PostgresUser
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
    "POSTGRES_PASSWORD"
)

foreach ($secret in $requiredSecrets) {
    gcloud secrets describe $secret 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "Required secret '$secret' is missing. Create it in Secret Manager before deploying."
    }
}

gcloud builds submit --config=cloudbuild.yaml --substitutions="_REGION=$Region,_API_SERVICE=$ApiService,_UI_SERVICE=$UiService,_CLOUD_SQL_CONNECTION_NAME=$CloudSqlConnectionName,_POSTGRES_DB=$PostgresDb,_POSTGRES_USER=$PostgresUser"
