# UC06 Student Feedback REST API

KIET IT317E DevOps Engineering ESE. UC06, Units 2 and 3, CO2 and CO3. Deployment region: Asia Pacific (Mumbai), `ap-south-1`.

**Live base URL**: `https://mit0deyrtc.execute-api.ap-south-1.amazonaws.com/demo`

## Demonstrate the working API

1. Open AWS CloudShell in Mumbai in the original account and choose the existing CloudShell environment. The demo token is in `~/uc06-ese-work/.demo-token` with owner-only permissions. View it privately with `cat ~/uc06-ese-work/.demo-token`; avoid screen-sharing the token. Do not commit, export, or send it. Use fictional feedback.
2. Import `UC06_Postman_Collection.json` into Postman. Create a local-only environment variable called `demoToken`, set it to that token and select the environment. The collection already contains the live URL. Run 01 through 10. To rerun a single update or delete, run Create first to obtain a fresh ID.
3. Open the Lambda function `uc06-feedback-ese` and alias `live`. Show the published versions, the current version and the empty extra-weight map after normal promotion.
4. Show CodePipeline `uc06-feedback-ese` with the CodeCommit revision and build logs. In the CodeBuild logs find the SAM validation, unit tests and deployment. Show the CodeDeploy deployment details and the CloudWatch Lambda Errors and API 5XX alarms.
5. Use the recorded canary evidence for a quick viva. If replaying a release, start the sampler before pushing a new release marker. A real canary takes about five minutes after the split begins, plus build and stack time.

| Method | Route | Result |
|---|---|---|
| GET | /health | 200; release marker in body and headers |
| POST | /feedback | 201; new UUID and feedback |
| GET | /feedback | 200; up to 25 records; optional `?cursor=<nextCursor>` |
| GET | /feedback/{id} | 200, 400 invalid UUID, or 404 missing |
| PUT | /feedback/{id} | 200, 400 invalid input, or 404 missing |
| DELETE | /feedback/{id} | 200 with deleted ID, or 404 if missing |

Request JSON for create and update is `{"comment":"Clear explanations","rating":5}`. The comment must contain 1–500 characters after trimming; rating must be a JSON integer from 1 to 5. App routes reject requests without the bearer token (401) and unsupported methods (405). Unexpected dependency failures generate Lambda errors and are surfaced by API Gateway as server errors. The collection uses `Authorization: Bearer {{demoToken}}`.

## Reproduce on a separate authorized AWS account

Use CloudShell and confirm the region. From the extracted source directory, run `bash scripts/bootstrap.sh` followed by `bash scripts/setup-pipeline.sh`. The first creates the runtime roles, private artifact bucket and private CodeCommit repository, then deploys the API. The second creates the pipeline and commits the current files to `main`. To reproduce v1 → v2 in a fresh account, set `RELEASE = "v1"` before bootstrapping and commit the v2 marker after the initial pipeline execution. Set the new endpoint in Postman. This workflow creates names prefixed with `uc06-feedback-ese`; use a separate account or rename the project consistently if those names are in use. The pipeline role is scoped to IDs from the initial API stack. Bootstrap and changes to pipeline IAM require an authorized provisioning identity; routine release commits use the project service roles.

```bash
cd ~/uc06-ese-work
export AWS_DEFAULT_REGION=ap-south-1 AWS_PAGER=''
python3 scripts/verify_live.py smoke --out evidence/smoke-rerun.json
python3 scripts/verify_live.py canary --out evidence/new-canary.json &
# Change the release marker to a new value. Commit and push only after starting the sampler.
```

## Source and runtime

- `src/app.py` handles REST proxy events, inference-free data validation, conditional DynamoDB writes, pagination, safe request metadata logs, and version headers.
- `template.yaml` declares the API, function, version/alias settings, CodeDeploy canary and CloudWatch alarms.
- `bootstrap.yaml` creates supporting resources and the runtime and CodeDeploy roles.
- `pipeline.yaml` creates EventBridge, CodePipeline, CodeBuild and scoped service roles.
- `buildspec.yml` runs SAM lint, eight unit tests, SAM build and deploy. CloudFormation invokes CodeDeploy using the SAM-generated alias update policy. CodePipeline waits for the CodeBuild release action to finish.
- `scripts/verify_live.py` makes real HTTPS requests, asserts status/response bodies and samples alias metadata. It saves no token.

## Optional repeatable verification

- To run the exact Postman collection from CloudShell, run `bash scripts/run_newman.sh`. The script uses Newman 6.2.1 and summarizes assertion and response counts. It removes the temporary raw reporter output because that output can contain an authorization header.
- The classroom rollback drill is `bash scripts/run_rollback_drill.sh`. Run this deliberately only against this lab, after the alias is stable on release v2. It creates a candidate commit that fails only authenticated health probes carrying the drill header, starts the probe, pushes, waits for the candidate pipeline result, then reverts the candidate commit and pushes the healthy source. Check both CloudWatch alarm transitions and the final alias. Ordinary API requests do not carry the drill header.
- Run `python3 scripts/collect_aws_evidence.py` to refresh the CloudFormation, pipeline, CodeBuild, CodeDeploy, CloudWatch and Lambda inventory. It redacts account IDs and does not read token values.

## Cost and scope

The lab uses synthetic data, a single regional API, Lambda at 128 MB, DynamoDB on demand, private S3 with lifecycle rules, seven-day logs, two standard alarms and a V1 pipeline with a small CodeBuild runner. No EC2, NAT gateway or private VPC is required. Free usage depends on account eligibility and prior usage. Persistent alarms, logs, repository and artifact storage can incur charges; use the AWS Pricing Calculator if estimating beyond a short classroom demo.

The demo bearer token is a shared secret for the classroom deployment. A production student service should use individual identity, authorization and rate limiting. Scan-based listing is acceptable for this small dataset; a longer-lived service would model query access patterns and isolate student data. Version rollback restores request routing and code; it does not undo data written by a release.

## Cleanup after the viva

Cleanup permanently removes this project's table, Git repository and artifacts. Keep the submitted evidence and final source first. Check that the names are exact and that the account and region are correct. In Mumbai CloudShell:

1. Disable the project trigger with `aws events disable-rule --name uc06-feedback-ese-main-push`. Wait for in-flight pipeline executions to finish.
2. Run `aws cloudformation delete-stack --stack-name uc06-feedback-ese-ci` followed by `aws cloudformation wait stack-delete-complete --stack-name uc06-feedback-ese-ci`.
3. Delete and wait for the application stack the same way with name `uc06-feedback-ese`.
4. Get the bucket name from the bootstrap stack's **Bucket** output. In the **S3 console**, select that exact project bucket and use **Empty** to remove all object versions and delete markers. A normal recursive rm does not empty a versioned bucket.
5. Delete and wait for stack `uc06-feedback-ese-bootstrap`. Check CloudFormation, CloudWatch log groups and alarms, and Lambda for leftover resources. Delete the private demo token from CloudShell when no longer needed.

## Submission material

- [Project report](docs/UC06_Project_Report.pdf) and [viva guide](docs/UC06_Viva_Guide.pdf)
- [Architecture diagram](docs/UC06_Architecture.png)
- [Postman collection](UC06_Postman_Collection.json)
- [AWS deployment inventory](evidence/aws-and-api/aws-inventory.json), [canary measurement](evidence/aws-and-api/v2-canary.json), [rollback evidence](evidence/aws-and-api/rollback.json), and [console screenshots](evidence/screenshots/)
- [Source ZIP](submission/UC06_Source.zip) and [deployment evidence ZIP](submission/UC06_Deployment_Evidence.zip)


<--------------------- AWS END SEM EXAMINATION README FILE ----------------------->