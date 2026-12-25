#!/usr/bin/env bash
# Removes Resibo from AWS, including every receipt, so it stops costing money.
source "$(dirname "$0")/common.sh"
need aws

echo "This permanently deletes the \"$STACK_NAME\" stack in $AWS_REGION: all receipts, photos and users."
read -r -p "Type $STACK_NAME to continue: " answer
[[ "$answer" == "$STACK_NAME" ]] || { echo "Nothing was deleted."; exit 1; }

# AWS refuses to delete a bucket that still has files in it.
for name in UploadBucketName WebsiteBucketName; do
  aws s3 rm "s3://$(output "$name")" --recursive --only-show-errors
done
aws cloudformation delete-stack --stack-name "$STACK_NAME"
echo "Deleting. This can take up to 45 minutes, because AWS is slow to release private network links."
aws cloudformation wait stack-delete-complete --stack-name "$STACK_NAME" && echo "Everything is gone."
