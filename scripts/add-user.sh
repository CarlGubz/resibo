#!/usr/bin/env bash
# Lets one person use Resibo. Amazon emails them a temporary password.
source "$(dirname "$0")/common.sh"
need aws
email="${1:?Usage: scripts/add-user.sh you@example.com}"
aws cognito-idp admin-create-user --user-pool-id "$(output UserPoolId)" --username "$email" \
  --user-attributes "Name=email,Value=$email" Name=email_verified,Value=true \
  --desired-delivery-mediums EMAIL >/dev/null
echo "Invited $email. The temporary password arrives by email and works for 7 days."
