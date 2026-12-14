#!/usr/bin/env bash
set -euo pipefail
export AWS_DEFAULT_REGION=ap-south-1 AWS_REGION=ap-south-1 AWS_PAGER=''
app=uc06-feedback-ese
bootstrap="$app-bootstrap"
out() {
  aws cloudformation describe-stacks --stack-name "$1" \
    --query "Stacks[0].Outputs[?OutputKey=='$2'].OutputValue | [0]" --output text
}
if [ ! -d .git ]; then
  git init -b main
  git config user.name 'UC06 Project'
  git config user.email 'uc06@example.invalid'
  git config credential.helper '!aws codecommit credential-helper $@'
  git config credential.UseHttpPath true
  git remote add origin "$(out "$bootstrap" RepositoryUrl)"
fi
git add .gitignore bootstrap.yaml pipeline.yaml template.yaml buildspec.yml src tests scripts
if ! git diff --cached --quiet; then
  git commit -m "Build Student Feedback API and SAM canary release pipeline"
fi
git push -u origin main
aws cloudformation deploy --template-file pipeline.yaml --stack-name "$app-ci" \
  --capabilities CAPABILITY_IAM --tags Project=UC06 --no-fail-on-empty-changeset \
  --parameter-overrides \
  ArtifactBucket="$(out "$bootstrap" Bucket)" ApiId="$(out "$app" ApiId)" \
  DeploymentApplication="$(out "$app" CodeDeployApplicationName)" \
  DeploymentGroup="$(out "$app" CodeDeployGroupName)" \
  RuntimeRoleArn="$(out "$bootstrap" RuntimeRoleArn)" CanaryRoleArn="$(out "$bootstrap" CanaryRoleArn)"
