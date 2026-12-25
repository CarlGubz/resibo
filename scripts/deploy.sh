#!/usr/bin/env bash
# Puts Resibo on AWS, or updates it. Safe to run again at any time.
source "$(dirname "$0")/common.sh"
for tool in aws sam npm curl python3.13; do need "$tool"; done

if [[ ! "$STACK_NAME" =~ ^[a-z][a-z0-9-]{1,30}$ ]]; then
  echo "STACK_NAME must be lowercase letters, numbers and dashes, because S3 buckets are named after it." >&2
  exit 1
fi
account="$(aws sts get-caller-identity --query Account --output text)"
echo "Deploying \"$STACK_NAME\" to AWS account $account in $AWS_REGION."

echo "1/5  Fetching Amazon's database certificates"
curl -fsS -o backend/src/certs/rds-global-bundle.pem \
  https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem

echo "2/5  Building and creating everything on AWS (the first time takes 10 to 20 minutes)"
(cd infra && sam build && sam deploy --stack-name "$STACK_NAME" --region "$AWS_REGION")

echo "3/5  Creating or updating the database tables"
reply="$(mktemp)"
trap 'rm -f "$reply"' EXIT
error="$(aws lambda invoke --function-name "$(output StartMigrationFunctionName)" \
  --cli-read-timeout 180 --query FunctionError --output text "$reply")"
if [[ "$error" != "None" ]]; then
  echo "Could not update the tables:" >&2
  cat "$reply" >&2
  echo >&2
  echo "For the full error, run: aws logs tail $(output LogGroupName) --region $AWS_REGION" >&2
  exit 1
fi

echo "4/5  Building the website"
(cd frontend && npm ci --no-fund --no-audit && npm run build)
cat > frontend/dist/config.json <<JSON
{
  "apiUrl": "$(output ApiUrl)",
  "auth": {
    "authority": "https://cognito-idp.$AWS_REGION.amazonaws.com/$(output UserPoolId)",
    "clientId": "$(output WebClientId)",
    "signInUrl": "$(output SignInUrl)"
  }
}
JSON

echo "5/5  Uploading the website"
bucket="$(output WebsiteBucketName)"
# Files in assets/ have a fingerprint in their name, so browsers may keep them for a year. They go
# first, so the new index.html never points at a file that isn't there yet.
aws s3 sync frontend/dist/assets "s3://$bucket/assets" --only-show-errors \
  --cache-control "public,max-age=31536000,immutable"
aws s3 sync frontend/dist "s3://$bucket" --only-show-errors --exclude "assets/*" --cache-control no-cache
aws cloudfront create-invalidation --distribution-id "$(output DistributionId)" --paths "/*" >/dev/null

echo
echo "Done. Resibo is at: $(output WebsiteUrl)"
echo "First time? Add yourself with: scripts/add-user.sh you@example.com"
