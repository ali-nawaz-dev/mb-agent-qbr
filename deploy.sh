#!/usr/bin/env bash
# deploy.sh — Build and deploy QBR Creator to AWS via SAM (CloudFormation).
#
# Usage:
#   chmod +x deploy.sh
#   ./deploy.sh                    # Deploy to production (stack: mb-business-review)
#   ./deploy.sh --stage dev        # Deploy to dev stack (mb-business-review-dev)
#   ./deploy.sh --guided           # First-time interactive guided deploy
#
# Prerequisites:
#   - AWS CLI configured (aws configure) or AWS_* env vars set
#   - AWS SAM CLI installed (brew install aws-sam-cli or pip install aws-sam-cli)
#   - S3 artifact bucket mb-business-review must exist (created automatically
#     on first deploy if you run --guided, or this script creates it for you)
#
# CloudFormation stack:  mb-business-review
# S3 artifact bucket:    mb-business-review  (sam-artifacts/ prefix)
# S3 data bucket:        mb-business-review  (decks/, insights/, snapshots/, etc.)

set -euo pipefail

# ─── Colour helpers ───────────────────────────────────────────────────────────
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

info()    { echo -e "${CYAN}[deploy]${NC} $*"; }
success() { echo -e "${GREEN}[deploy]${NC} $*"; }
warn()    { echo -e "${YELLOW}[deploy]${NC} $*"; }
error()   { echo -e "${RED}[deploy] ERROR:${NC} $*" >&2; }

# ─── Defaults ─────────────────────────────────────────────────────────────────
STAGE="prod"
GUIDED=false
STACK_NAME="mb-business-review"
S3_BUCKET="mb-business-review"
TEMPLATE="aws/template.yaml"

# ─── Parse arguments ──────────────────────────────────────────────────────────
while [[ $# -gt 0 ]]; do
    case "$1" in
        --stage)
            STAGE="${2:?'--stage requires a value (dev|prod)'}"
            shift 2
            ;;
        --guided)
            GUIDED=true
            shift
            ;;
        --help|-h)
            echo "Usage: ./deploy.sh [--stage dev|prod] [--guided]"
            exit 0
            ;;
        *)
            error "Unknown argument: $1"
            exit 1
            ;;
    esac
done

# Adjust stack name for dev
if [ "$STAGE" = "dev" ]; then
    STACK_NAME="mb-business-review-dev"
fi

# ─── Project root ─────────────────────────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo ""
echo -e "${BOLD}╔══════════════════════════════════════════════╗${NC}"
echo -e "${BOLD}║        QBR Creator — AWS Deployment         ║${NC}"
echo -e "${BOLD}╚══════════════════════════════════════════════╝${NC}"
echo ""
info "Stage:  $STAGE"
info "Stack:  $STACK_NAME"
info "Bucket: $S3_BUCKET"
info "Template: $TEMPLATE"
echo ""

# ─── 1. Check prerequisites ───────────────────────────────────────────────────
info "Checking prerequisites..."

if ! command -v aws &>/dev/null; then
    error "AWS CLI not found. Install it: https://docs.aws.amazon.com/cli/latest/userguide/install-cliv2.html"
    exit 1
fi

if ! command -v sam &>/dev/null; then
    error "AWS SAM CLI not found."
    echo ""
    echo "  Install options:"
    echo "    brew install aws-sam-cli                       (macOS / Homebrew)"
    echo "    pip install aws-sam-cli                        (pip)"
    echo "    https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html"
    exit 1
fi

success "AWS CLI: $(aws --version 2>&1 | head -1)"
success "SAM CLI: $(sam --version)"

# ─── 2. Resolve AWS region ────────────────────────────────────────────────────
# Priority: AWS_REGION env var → .env file → AWS CLI default → us-east-1
if [ -z "${AWS_REGION:-}" ]; then
    if [ -f ".env" ]; then
        # shellcheck disable=SC2046
        export $(grep -E '^AWS_REGION=' .env | xargs) 2>/dev/null || true
    fi
fi
AWS_REGION="${AWS_REGION:-$(aws configure get region 2>/dev/null || echo 'us-east-1')}"
export AWS_REGION
info "Region: $AWS_REGION"

# ─── 3. Verify AWS credentials ────────────────────────────────────────────────
info "Verifying AWS credentials..."
if ! aws sts get-caller-identity --output text --query 'Account' &>/dev/null; then
    error "AWS credentials are not configured or are invalid."
    echo ""
    echo "  Configure credentials:"
    echo "    aws configure                                 (interactive)"
    echo "    export AWS_ACCESS_KEY_ID=...                  (env vars)"
    echo "    export AWS_SECRET_ACCESS_KEY=..."
    exit 1
fi
ACCOUNT_ID=$(aws sts get-caller-identity --output text --query 'Account')
success "Authenticated as account $ACCOUNT_ID"

# ─── 4. Ensure SAM artifact bucket exists ────────────────────────────────────
info "Checking S3 artifact bucket s3://$S3_BUCKET ..."
if aws s3 ls "s3://$S3_BUCKET" &>/dev/null; then
    success "Bucket s3://$S3_BUCKET exists."
else
    info "Bucket s3://$S3_BUCKET not found — creating it..."
    if [ "$AWS_REGION" = "us-east-1" ]; then
        aws s3api create-bucket --bucket "$S3_BUCKET" --region "$AWS_REGION"
    else
        aws s3api create-bucket \
            --bucket "$S3_BUCKET" \
            --region "$AWS_REGION" \
            --create-bucket-configuration LocationConstraint="$AWS_REGION"
    fi
    # Enable versioning on the data bucket
    aws s3api put-bucket-versioning \
        --bucket "$S3_BUCKET" \
        --versioning-configuration Status=Enabled
    success "Bucket s3://$S3_BUCKET created."
fi

# ─── 5. Collect sensitive parameters ─────────────────────────────────────────
# Load from .env if available, otherwise prompt.
if [ -f ".env" ]; then
    # shellcheck disable=SC2046
    export $(grep -E '^(OPENAI_API_KEY|ANTHROPIC_API_KEY|QBR_AGENT_MODEL)=' .env | xargs) 2>/dev/null || true
fi

OPENAI_API_KEY="${OPENAI_API_KEY:-}"
ANTHROPIC_API_KEY="${ANTHROPIC_API_KEY:-}"
QBR_AGENT_MODEL="${QBR_AGENT_MODEL:-openai}"

if [ -z "$OPENAI_API_KEY" ] && [ -z "$ANTHROPIC_API_KEY" ]; then
    warn "No OPENAI_API_KEY or ANTHROPIC_API_KEY found in environment or .env."
    warn "The deployed functions will have empty API keys. Set them in .env before deploying."
fi

PARAM_OVERRIDES="Stage=$STAGE QBRAgentModel=$QBR_AGENT_MODEL"
[ -n "$OPENAI_API_KEY" ]    && PARAM_OVERRIDES="$PARAM_OVERRIDES OpenAIApiKey=$OPENAI_API_KEY"
[ -n "$ANTHROPIC_API_KEY" ] && PARAM_OVERRIDES="$PARAM_OVERRIDES AnthropicApiKey=$ANTHROPIC_API_KEY"

# ─── 6. SAM build ─────────────────────────────────────────────────────────────
echo ""
info "Building Lambda functions and layers..."
echo ""

sam build \
    --template-file "$TEMPLATE" \
    --cached \
    --parallel

success "SAM build complete."

# ─── 7. SAM deploy ────────────────────────────────────────────────────────────
echo ""
info "Deploying stack '$STACK_NAME' to AWS ($AWS_REGION)..."
echo ""

if [ "$GUIDED" = true ]; then
    sam deploy \
        --template-file "$TEMPLATE" \
        --guided \
        --stack-name "$STACK_NAME" \
        --s3-bucket "$S3_BUCKET" \
        --s3-prefix "sam-artifacts" \
        --region "$AWS_REGION" \
        --capabilities CAPABILITY_IAM \
        --parameter-overrides $PARAM_OVERRIDES
else
    sam deploy \
        --template-file "$TEMPLATE" \
        --stack-name "$STACK_NAME" \
        --s3-bucket "$S3_BUCKET" \
        --s3-prefix "sam-artifacts" \
        --region "$AWS_REGION" \
        --capabilities CAPABILITY_IAM \
        --no-confirm-changeset \
        --no-fail-on-empty-changeset \
        --parameter-overrides $PARAM_OVERRIDES
fi

# ─── 8. Print stack outputs ───────────────────────────────────────────────────
echo ""
info "Fetching stack outputs..."
aws cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --region "$AWS_REGION" \
    --query 'Stacks[0].Outputs[*].[OutputKey,OutputValue]' \
    --output table

echo ""
echo -e "${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
success "Deployment complete!  Stack: $STACK_NAME  Region: $AWS_REGION"
echo -e "${BOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
