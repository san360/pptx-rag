#!/usr/bin/env bash
#
# Deletes ALL documents from the Azure AI Search index.
# Reads connection info from the .env file in the repo root.
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
ENV_FILE="${REPO_ROOT}/.env"

# --- Load .env ---------------------------------------------------------------
if [[ ! -f "$ENV_FILE" ]]; then
    echo "ERROR: .env file not found at ${ENV_FILE}" >&2
    exit 1
fi

while IFS='=' read -r key value; do
    # skip blanks and comments
    [[ -z "$key" || "$key" =~ ^[[:space:]]*# ]] && continue
    key=$(echo "$key" | xargs)
    value=$(echo "$value" | xargs | sed -e "s/^[\"']//" -e "s/[\"']$//")
    export "$key"="$value"
done < "$ENV_FILE"

# --- Validate required vars ---------------------------------------------------
: "${AZURE_SEARCH_SERVICE_ENDPOINT:?Missing AZURE_SEARCH_SERVICE_ENDPOINT in .env}"
: "${AZURE_SEARCH_ADMIN_KEY:?Missing AZURE_SEARCH_ADMIN_KEY in .env}"
: "${AZURE_SEARCH_INDEX_NAME:=pptx-slides}"

API_VERSION="2024-07-01"
BATCH_SIZE=1000

echo "Index:    ${AZURE_SEARCH_INDEX_NAME}"
echo "Endpoint: ${AZURE_SEARCH_SERVICE_ENDPOINT}"
echo ""

# --- Count documents ----------------------------------------------------------
count_docs() {
    curl -s \
        "${AZURE_SEARCH_SERVICE_ENDPOINT}/indexes/${AZURE_SEARCH_INDEX_NAME}/docs/\$count?api-version=${API_VERSION}" \
        -H "api-key: ${AZURE_SEARCH_ADMIN_KEY}" \
        -H "Content-Type: application/json"
}

TOTAL=$(count_docs)
echo "Documents in index: ${TOTAL}"

if [[ "$TOTAL" == "0" ]]; then
    echo "Index is already empty. Nothing to do."
    exit 0
fi

echo ""
read -rp "Delete all ${TOTAL} documents? [y/N] " confirm
if [[ ! "$confirm" =~ ^[Yy]$ ]]; then
    echo "Aborted."
    exit 0
fi

# --- Delete in batches --------------------------------------------------------
deleted=0

while true; do
    # Fetch a batch of document IDs
    response=$(curl -s \
        "${AZURE_SEARCH_SERVICE_ENDPOINT}/indexes/${AZURE_SEARCH_INDEX_NAME}/docs?api-version=${API_VERSION}&\$select=id&\$top=${BATCH_SIZE}" \
        -H "api-key: ${AZURE_SEARCH_ADMIN_KEY}" \
        -H "Content-Type: application/json")

    ids=$(echo "$response" | jq -r '.value[].id // empty')

    if [[ -z "$ids" ]]; then
        break
    fi

    # Build the batch delete payload
    actions=""
    while IFS= read -r id; do
        [[ -z "$id" ]] && continue
        actions="${actions}{\"@search.action\":\"delete\",\"id\":\"${id}\"},"
    done <<< "$ids"

    # Remove trailing comma and wrap in JSON
    actions="${actions%,}"
    payload="{\"value\":[${actions}]}"

    # Send the delete batch
    result=$(curl -s -w "\n%{http_code}" \
        "${AZURE_SEARCH_SERVICE_ENDPOINT}/indexes/${AZURE_SEARCH_INDEX_NAME}/docs/index?api-version=${API_VERSION}" \
        -H "api-key: ${AZURE_SEARCH_ADMIN_KEY}" \
        -H "Content-Type: application/json" \
        -X POST \
        -d "$payload")

    http_code=$(echo "$result" | tail -1)
    body=$(echo "$result" | sed '$d')

    if [[ "$http_code" -ge 400 ]]; then
        echo "ERROR: Delete request failed (HTTP ${http_code}):" >&2
        echo "$body" >&2
        exit 1
    fi

    batch_count=$(echo "$ids" | grep -c .)
    deleted=$((deleted + batch_count))
    echo "Deleted ${deleted} documents so far..."
done

echo ""
echo "Done. Removed ${deleted} documents from '${AZURE_SEARCH_INDEX_NAME}'."
remaining=$(count_docs)
echo "Documents remaining: ${remaining}"
