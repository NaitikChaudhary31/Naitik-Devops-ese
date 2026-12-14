UC06 AWS deployment evidence
============================

All timestamps in JSON are UTC. The AWS Console shows India Standard Time in its local view.

aws-inventory.json
  AWS CLI output for the three CloudFormation stacks and their physical resources,
  API Gateway resources, Lambda versions and alias, DynamoDB and a synthetic record,
  CodePipeline, CodeBuild, CodeDeploy, CloudWatch alarms and sampled Lambda logs.

v1-smoke.json and v2-smoke.json
  Live HTTPS checks before and after promotion, including response JSON, HTTP statuses,
  release headers and actual Lambda execution versions. UUIDs are synthetic test records.

v2-canary.json
  Health-response counts per UTC sampling window plus AWS alias snapshots.
  A closing alias with an empty weight map identifies the window that crossed promotion.
  The separate after section verifies the promoted version with a fresh sample.

rollback.json
  Canary probe results during an intentional, authenticated failure simulation.
  Error response headers from API Gateway can be absent when Lambda raises an error.
  AWS deployment and alarm history in aws-inventory.json corroborate the recovery.

newman-summary.json
  Results from running the delivered Postman collection through the official Newman CLI.

JPEG files
  Captured AWS Console screens for the weighted alias and successful release.
  The top navigation bars were cropped, and AWS account IDs in captured revision
  ARNs were redacted where visible. The deployment status and weights are unchanged.

No bearer token or AWS credential is included.
