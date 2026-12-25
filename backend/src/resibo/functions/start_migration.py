"""Lambda 6, "start_migration". Fetches the database admin password and starts "migrate".

Secrets Manager (Azure: Key Vault) can't be reached from inside our private network, and the
database can't be reached from outside it. So this function stands outside and passes the login in.
The password never touches your computer, a file, or a log.
"""

import json
import os


def handler(event: dict, context: object) -> dict:
    import boto3

    secret = boto3.client("secretsmanager").get_secret_value(SecretId=os.environ["DB_SECRET_ARN"])
    login = json.loads(secret["SecretString"])
    response = boto3.client("lambda").invoke(
        FunctionName=os.environ["MIGRATE_FUNCTION"],
        Payload=json.dumps({"username": login["username"], "password": login["password"]}),
    )
    if response.get("FunctionError"):
        raise RuntimeError("The migrate function failed. Its error is in the log group.")
    return {"status": "ok"}
