import json
import re
from pathlib import Path
import subprocess

name = "uc06-feedback-ese"
def aws(*args):
    return json.loads(subprocess.check_output(["aws","--no-cli-pager","--region","ap-south-1", *args,"--output","json"],text=True))

s = {}
stack_outputs = {}
s["stacks"] = []
for suffix in ("", "-ci", "-bootstrap"):
    stack = name + suffix
    desc = aws("cloudformation","describe-stacks","--stack-name",stack)["Stacks"][0]
    outputs = {v["OutputKey"]:v["OutputValue"] for v in desc.get("Outputs",[])}
    stack_outputs.update(outputs)
    resources = aws("cloudformation","list-stack-resources","--stack-name",stack)["StackResourceSummaries"]
    s["stacks"].append({"name":stack,"status":desc["StackStatus"],"lastUpdated":desc.get("LastUpdatedTime"),
                        "outputs":outputs,"resources":[[r["LogicalResourceId"],r.get("PhysicalResourceId"),r["ResourceType"],r["ResourceStatus"]] for r in resources]})
s["apiRoutes"] = aws("apigateway","get-resources","--rest-api-id",stack_outputs["ApiId"],
                     "--query","items[].[path,keys(resourceMethods || `{}`)]")
s["aliases"] = aws("lambda","list-aliases","--function-name",name)
s["versions"] = aws("lambda","list-versions-by-function","--function-name",name,
                    "--query","Versions[].[Version,LastModified,CodeSha256]")
s["dynamodb"] = aws("dynamodb","describe-table","--table-name",name+"-records",
                    "--query","Table.[TableName,TableStatus,KeySchema,BillingModeSummary]")
s["sampleRecords"] = aws("dynamodb","scan","--table-name",name+"-records","--consistent-read","--limit","5",
                         "--query","Items")
s["pipeline"] = aws("codepipeline","list-pipeline-executions","--pipeline-name",name,"--max-results","10",
                    "--query","pipelineExecutionSummaries[].[pipelineExecutionId,status,startTime,lastUpdateTime,sourceRevisions[0].revisionId,sourceRevisions[0].revisionSummary]")
ids = aws("codebuild","list-builds-for-project","--project-name",name,"--query","ids[:10]")
s["builds"] = aws("codebuild","batch-get-builds","--ids",*ids,"--query",
             "builds[].[id,buildStatus,startTime,endTime,resolvedSourceVersion,logs.streamName,phases[].[phaseType,phaseStatus]]") if ids else []
deployapp=stack_outputs["CodeDeployApplicationName"]
deploygroup=stack_outputs["CodeDeployGroupName"]
s["deploymentGroup"] = aws("deploy","get-deployment-group","--application-name",deployapp,"--deployment-group-name",deploygroup,
                           "--query","deploymentGroupInfo.[applicationName,deploymentGroupName,deploymentConfigName,alarmConfiguration,autoRollbackConfiguration]")
deploys = aws("deploy","list-deployments","--application-name",deployapp,"--deployment-group-name",deploygroup)["deployments"]
s["deployments"] = aws("deploy","batch-get-deployments","--deployment-ids",*deploys[:10],"--query",
                       "deploymentsInfo[].[deploymentId,status,createTime,startTime,completeTime,errorInformation,rollbackInfo,deploymentConfigName]") if deploys else []
s["alarms"] = aws("cloudwatch","describe-alarms","--alarm-name-prefix",name,"--query",
                  "MetricAlarms[].[AlarmName,StateValue,MetricName,Period,Threshold,TreatMissingData,StateUpdatedTimestamp]")
s["alarmTransitions"] = {}
for alarm in s["alarms"]:
    s["alarmTransitions"][alarm[0]] = aws("cloudwatch","describe-alarm-history","--alarm-name",alarm[0],
                                          "--history-item-type","StateUpdate","--max-records","8","--query",
                                          "AlarmHistoryItems[].[Timestamp,HistorySummary]")
s["lambdaLogs"] = aws("logs","filter-log-events","--log-group-name","/aws/lambda/"+name,"--max-items","8",
                      "--filter-pattern",'"request_id="',"--query","events[].[timestamp,message]")
for alias in s["aliases"].get("Aliases",[]):
    alias.pop("AliasArn",None)
    alias.pop("RevisionId",None)
path = Path("evidence/aws-inventory.json")
path.parent.mkdir(exist_ok=True)
path.write_text(re.sub(r"(?<=:)\d{12}(?=:)", "ACCOUNT_ID", json.dumps(s,indent=2))+"\n")
print(path)
