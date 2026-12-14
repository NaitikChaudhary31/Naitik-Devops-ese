#!/usr/bin/env bash
set -euo pipefail
export AWS_DEFAULT_REGION=ap-south-1 AWS_REGION=ap-south-1 AWS_PAGER=''
app=uc06-feedback-ese
bootstrap="$app-bootstrap"
out() {
  aws cloudformation describe-stacks --stack-name "$1" \
    --query "Stacks[0].Outputs[?OutputKey=='$2'].OutputValue | [0]" --output text
}
aws cloudformation deploy --template-file bootstrap.yaml --stack-name "$bootstrap" \
  --capabilities CAPABILITY_IAM --tags Project=UC06 --no-fail-on-empty-changeset
bucket=$(out "$bootstrap" Bucket)
runtime=$(out "$bootstrap" RuntimeRoleArn)
deploy=$(out "$bootstrap" CanaryRoleArn)
umask 077
if [ ! -s .demo-token ]; then
  python3 -c 'import secrets; print(secrets.token_urlsafe(32))' > .demo-token
fi
sam validate --template-file template.yaml
sam build --template-file template.yaml
sam deploy --stack-name "$app" --s3-bucket "$bucket" --s3-prefix releases \
  --no-confirm-changeset --no-fail-on-empty-changeset --tags Project=UC06 \
  --parameter-overrides "DemoToken=$(cat .demo-token)" LambdaRoleArn="$runtime" CodeDeployRoleArn="$deploy"
printf '\nBASELINE_API=%s\n' "$(out "$app" ApiUrl)"
