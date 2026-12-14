"""Student feedback API. The Lambda runtime provides boto3."""
import base64
import binascii
import hmac
import json
import logging
import os
import uuid

import boto3
from botocore.exceptions import ClientError

TABLE = boto3.resource("dynamodb").Table(os.environ["TABLE"])
DEMO_TOKEN = os.environ["DEMO_TOKEN"]
RELEASE = "v2"
LOG = logging.getLogger(__name__)
LOG.setLevel(logging.INFO)


def response(status, body, version):
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Cache-Control": "no-store",
            "X-Release": RELEASE,
            "X-Lambda-Version": version,
        },
        "body": json.dumps(body, default=int),
    }


def read_feedback(event):
    body = event.get("body") or ""
    try:
        if event.get("isBase64Encoded"):
            body = base64.b64decode(body, validate=True).decode("utf-8")
        data = json.loads(body)
    except (ValueError, TypeError, binascii.Error):
        return None
    if not isinstance(data, dict) or set(data) != {"comment", "rating"}:
        return None
    comment = data["comment"]
    rating = data["rating"]
    if not isinstance(comment, str) or not 1 <= len(comment.strip()) <= 500:
        return None
    try:
        comment.encode("utf-8")
    except UnicodeEncodeError:
        return None
    if type(rating) is not int or not 1 <= rating <= 5:
        return None
    return {"comment": comment.strip(), "rating": rating}


def valid_id(value):
    try:
        return str(uuid.UUID(value)) == value
    except (ValueError, TypeError, AttributeError):
        return False


def route(event):
    method = event.get("httpMethod")
    key = (event.get("pathParameters") or {}).get("id")
    if key is not None and not valid_id(key):
        return 400, {"error": "Use a valid feedback UUID."}
    if event.get("resource") == "/health" and method == "GET":
        return 200, {"status": "ok", "release": RELEASE}
    if method == "GET" and key:
        item = TABLE.get_item(Key={"id": key}, ConsistentRead=True).get("Item")
        return (200, item) if item else (404, {"error": "Feedback was not found."})
    if method == "GET":
        cursor = (event.get("queryStringParameters") or {}).get("cursor")
        if cursor is not None and not valid_id(cursor):
            return 400, {"error": "Use the nextCursor returned by the previous page."}
        params = {"Limit": 25, "ConsistentRead": True}
        if cursor:
            params["ExclusiveStartKey"] = {"id": cursor}
        result = TABLE.scan(**params)
        return 200, {"items": result["Items"], "nextCursor": result.get("LastEvaluatedKey", {}).get("id")}
    if (method == "POST" and not key) or (method == "PUT" and key):
        fields = read_feedback(event)
        if fields is None:
            return 400, {"error": "Send only a comment (1-500 characters) and an integer rating (1-5)."}
        item = {"id": key or str(uuid.uuid4()), **fields}
        condition = "attribute_exists(id)" if key else "attribute_not_exists(id)"
        TABLE.put_item(Item=item, ConditionExpression=condition)
        return (200 if key else 201), item
    if method == "DELETE" and key:
        TABLE.delete_item(Key={"id": key}, ConditionExpression="attribute_exists(id)")
        return 200, {"deleted": key}
    return 405, {"error": "Method not allowed on this route."}


def handler(event, context):
    version = context.function_version
    headers = {key.lower(): value for key, value in (event.get("headers") or {}).items()}
    authorization = headers.get("authorization", "")
    if not hmac.compare_digest(authorization.encode(), f"Bearer {DEMO_TOKEN}".encode()):
        return response(401, {"error": "A valid demo bearer token is required."}, version)
    try:
        status, body = route(event)
    except ClientError as error:
        if error.response["Error"]["Code"] == "ConditionalCheckFailedException":
            status = 409 if event.get("httpMethod") == "POST" else 404
            body = {"error": "A conflicting ID exists." if status == 409 else "Feedback was not found."}
        else:
            LOG.exception("Storage request failed request_id=%s", context.aws_request_id)
            raise
    LOG.info("request_id=%s method=%s route=%s status=%s release=%s version=%s",
             context.aws_request_id, event.get("httpMethod"), event.get("resource"),
             status, RELEASE, version)
    return response(status, body, version)
