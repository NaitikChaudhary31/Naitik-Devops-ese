import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from botocore.exceptions import ClientError

os.environ.update(TABLE="local", DEMO_TOKEN="local-test-token")
with patch("boto3.resource"):
    from src import app

ID = "22d591da-00ac-4eb9-8dd1-31508da3caaa"
CTX = SimpleNamespace(function_version="7", aws_request_id="test")


class HandlerTest(unittest.TestCase):
    def setUp(self):
        self.table = MagicMock()
        mock = patch.object(app, "TABLE", self.table)
        mock.start()
        self.addCleanup(mock.stop)

    def invoke(self, method="GET", key=None, body=None, cursor=None, auth=True, health=False):
        return app.handler({
            "httpMethod": method,
            "resource": "/health" if health else ("/feedback/{id}" if key else "/feedback"),
            "headers": {"authorization": "Bearer local-test-token"} if auth else {},
            "body": body,
            "pathParameters": {"id": key} if key else None,
            "queryStringParameters": {"cursor": cursor} if cursor else None,
        }, CTX)

    def test_create(self):
        result = self.invoke("POST", body='{"comment":" Nice ","rating":5}')
        data = json.loads(result["body"])
        self.assertEqual((201, "Nice", 5), (result["statusCode"], data["comment"], data["rating"]))
        self.assertTrue(app.valid_id(data["id"]))

    def test_read_and_missing(self):
        self.table.get_item.side_effect = [{"Item": {"id": ID}}, {}]
        self.assertEqual(self.invoke(key=ID)["statusCode"], 200)
        self.assertEqual(self.invoke(key=ID)["statusCode"], 404)

    def test_list_cursor(self):
        self.table.scan.return_value = {"Items": [], "LastEvaluatedKey": {"id": ID}}
        result = self.invoke(cursor=ID)
        self.assertEqual(json.loads(result["body"])["nextCursor"], ID)
        self.assertEqual(self.table.scan.call_args.kwargs["ExclusiveStartKey"], {"id": ID})

    def test_update_and_delete(self):
        self.assertEqual(self.invoke("PUT", ID, '{"comment":"Updated","rating":4}')["statusCode"], 200)
        self.table.put_item.assert_called_with(Item={"id": ID, "comment": "Updated", "rating": 4},
                                               ConditionExpression="attribute_exists(id)")
        self.assertEqual(self.invoke("DELETE", ID)["statusCode"], 200)
        self.table.delete_item.assert_called_with(Key={"id": ID}, ConditionExpression="attribute_exists(id)")

    def test_validation(self):
        for data in ("{", "[]", '{"comment":"  ","rating":5}', '{"comment":"ok","rating":true}',
                     '{"comment":"ok","rating":6}', '{"comment":"ok","rating":4.0}'):
            with self.subTest(data=data):
                self.assertEqual(self.invoke("POST", body=data)["statusCode"], 400)
        self.assertEqual(self.invoke(key="bad")["statusCode"], 400)
        self.assertEqual(self.invoke(cursor="bad")["statusCode"], 400)
        self.table.put_item.assert_not_called()

    def test_auth_and_health(self):
        self.assertEqual(self.invoke(auth=False)["statusCode"], 401)
        result = self.invoke(health=True)
        self.assertEqual(result["headers"]["X-Lambda-Version"], "7")
        self.assertEqual(json.loads(result["body"])["release"], app.RELEASE)

    def test_conditional_missing(self):
        self.table.delete_item.side_effect = ClientError(
            {"Error": {"Code": "ConditionalCheckFailedException"}}, "DeleteItem")
        self.assertEqual(self.invoke("DELETE", ID)["statusCode"], 404)

    def test_unexpected_error_reaches_lambda_metric(self):
        self.table.get_item.side_effect = ClientError(
            {"Error": {"Code": "InternalServerError"}}, "GetItem")
        with self.assertLogs(app.LOG, level="ERROR"), self.assertRaises(ClientError):
            self.invoke(key=ID)


if __name__ == "__main__":
    unittest.main()
