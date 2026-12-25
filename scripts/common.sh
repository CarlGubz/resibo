# Shared by the other scripts. Change these by setting them first, for example:
#   STACK_NAME=resibo-test scripts/deploy.sh
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

export STACK_NAME="${STACK_NAME:-resibo}"
export AWS_REGION="${AWS_REGION:-ap-southeast-1}"
export AWS_DEFAULT_REGION="$AWS_REGION"
export AWS_PAGER=""

need() {
  command -v "$1" >/dev/null || { echo "Missing tool: $1. See \"What you need\" in README.md." >&2; exit 1; }
}

# Read one of the values listed under Outputs in infra/template.yaml.
output() {
  aws cloudformation describe-stacks --stack-name "$STACK_NAME" --output text \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue"
}
