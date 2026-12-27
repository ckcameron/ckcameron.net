"""Offline proof of SDK SigV4 request construction and DynamoDB parsing, not a real AWS call."""
import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.credentials import Credentials
from botocore.stub import Stubber
from botocore.config import Config
creds = Credentials("test-access", "test-secret")
request = AWSRequest(method="POST", url="https://dynamodb.us-west-2.amazonaws.com/",data=b"{}",headers={"X-Amz-Target":"DynamoDB_20120810.GetItem","Content-Type":"application/x-amz-json-1.0"})
SigV4Auth(creds,"dynamodb","us-west-2").add_auth(request)
assert request.headers["Authorization"].startswith("AWS4-HMAC-SHA256 Credential=test-access/")
client=boto3.client("dynamodb",region_name="us-west-2",aws_access_key_id="test-access",aws_secret_access_key="test-secret",config=Config(connect_timeout=2,read_timeout=3,retries={"total_max_attempts":1}))
key={"slot":{"S":"slot-1"}}
with Stubber(client) as s:
    s.add_response("get_item",{"Item":key},{"TableName":"demo-session-test","Key":key})
    assert client.get_item(TableName="demo-session-test",Key=key)["Item"]==key
print("Offline DynamoDB SigV4 and SDK stub verified.")
