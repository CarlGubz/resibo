# From Azure Functions to AWS Lambda

For a developer who knows Azure Functions in Python. Each section shows the Azure version of something in this project, then the AWS version.

- [The main difference](#the-main-difference)
- [The four triggers, side by side](#the-four-triggers-side-by-side)
- [Permissions](#permissions)
- [Differences that catch people out](#differences-that-catch-people-out)
- [Everyday commands](#everyday-commands)
- [Exercises](#exercises)

## The main difference

On Azure, a **decorator in your Python code** says what starts a function and where its output goes. The Functions host reads it and does the connecting for you.

On AWS, your code is **a plain function that takes a dictionary**. What starts it is written in the template, and you send output yourself with the AWS library, `boto3`.

| | Azure Functions (Python v2) | AWS Lambda |
| --- | --- | --- |
| What starts it | `@app.queue_trigger(...)` in the code | `Events:` in `template.yaml` |
| What it receives | A typed object, such as `func.QueueMessage` | `event`, a dictionary |
| Sending output | An output binding | A `boto3` call |
| Unit you deploy and scale | The Function App | Each function |
| Settings file | `host.json` | `template.yaml` |

You write a little more code on AWS. In return, a function is easy to test, because you can call it with a dictionary. That is what `backend/tests/test_functions.py` does.

## The four triggers, side by side

### 1. A web request

```python
# Azure
import azure.functions as func
from resibo.api import app as fastapi_app

app = func.AsgiFunctionApp(app=fastapi_app, http_auth_level=func.AuthLevel.ANONYMOUS)
```

```python
# AWS: functions/api.py
from mangum import Mangum
from resibo.api import app

handler = Mangum(app, lifespan="off")
```

```yaml
# AWS: infra/template.yaml
Events:
  Get: { Type: HttpApi, Properties: { ApiId: !Ref Api, Method: GET, Path: "/api/{proxy+}" } }
```

FastAPI is the same on both. Lambda has no web address of its own by default, so **API Gateway** receives the request, checks the sign-in token, and passes it on.

### 2. A new file

```python
# Azure
@app.blob_trigger(arg_name="file", path="uploads/receipts/{owner}/{name}",
                  connection="Storage", source="EventGrid")
@app.queue_output(arg_name="results", queue_name="results", connection="Storage")
def read_receipt(file: func.InputStream, results: func.Out[str]) -> None:
    results.set(json.dumps(read(file.read())))
```

```python
# AWS: functions/read_receipt.py (shortened)
def handler(event, context):
    for record in event["Records"]:
        bucket = record["s3"]["bucket"]["name"]
        key = unquote_plus(record["s3"]["object"]["key"])
        get_queue().send(read(bucket, key))
```

Azure gives you the **file**. AWS gives you its **address**, and you decide whether to download it. Here we never do, because Textract can read straight from S3.

### 3. A queue message

```python
# Azure: called once per message
@app.queue_trigger(arg_name="message", queue_name="results", connection="Storage")
def save_receipt(message: func.QueueMessage) -> None:
    save(message.get_json())
```

```python
# AWS: functions/save_receipt.py (shortened). Called with a batch of messages
def handler(event, context):
    failures = []
    for record in event["Records"]:
        try:
            save(json.loads(record["body"]))
        except Exception:
            failures.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failures}
```

**This is the most common beginner mistake on AWS.** Lambda receives messages in batches. If you just raise an error, the *whole* batch is retried, including messages that already worked. Returning `batchItemFailures` retries only the bad ones. It also needs `FunctionResponseTypes: [ReportBatchItemFailures]` in the template, or AWS ignores what you return.

On Azure, a message that fails 5 times moves to a `results-poison` queue by itself. On AWS you create that queue and connect it. See `FailedQueue` and `RedrivePolicy` in the template.

### 4. A timer

```python
# Azure: second, minute, hour, day, month, weekday
@app.timer_trigger(schedule="0 0 2 * * *", arg_name="timer")
def clean_up(timer: func.TimerRequest) -> None: ...
```

```yaml
# AWS: minute, hour, day, month, weekday, year
ScheduleExpression: cron(0 2 * * ? *)
ScheduleExpressionTimezone: Asia/Manila
```

Both have six parts, but **not the same six**. Azure starts with seconds, and AWS ends with the year. AWS also needs a `?` in either the day or the weekday.

## Permissions

On Azure you turn on a managed identity for the app, then give it roles. On AWS, **each function gets its own role**, and you list what it may do:

```yaml
Policies:
  - Statement:
      Effect: Allow
      Action: s3:GetObject
      Resource: arn:aws:s3:::my-bucket/receipts/*
```

Everything not listed is refused. When you see `AccessDenied`, the message names the missing action. Add that one action and nothing wider.

Logging in to PostgreSQL works the same way on both clouds: ask for a short-lived token and use it as the password.

```python
# Azure
token = DefaultAzureCredential().get_token("https://ossrdbms-aad.database.windows.net/.default").token

# AWS: db.py
token = boto3.client("rds").generate_db_auth_token(DBHostname=host, Port=5432, DBUsername=user)
```

## Differences that catch people out

| Topic | Azure Functions | AWS Lambda |
| --- | --- | --- |
| **Longest run** | Flex Consumption: 30 minutes by default, and can be unlimited. Older Consumption plan: 10 minutes at most | 15 minutes at most |
| **Longest web request** | 230 seconds | 30 seconds through this kind of API Gateway |
| **Requests at once** | One instance can handle many | **One instance handles one at a time.** Ten requests at once means ten instances |
| **Database connections** | Many requests can share an instance's pool | Every instance opens its own, so a busy moment can use up a small database. See `pool_size=1` in `db.py` and `MaximumConcurrency` in the template |
| **CPU** | Comes with the instance size | Grows with memory. More memory can cost the same, because the function finishes sooner |
| **Private network** | The app can join a virtual network and still reach the internet | A function in a VPC **loses internet access** unless you pay for an exit |
| **Uploads** | Large bodies are possible | 6 MB per request, so send files straight to S3 |
| **Long workflows** | Durable Functions | Step Functions, or Lambda durable functions |
| **Running locally** | `func start` with the Azurite storage emulator | `sam local invoke`, or this project's practice mode |

Sources: [Azure hosting plans](https://learn.microsoft.com/azure/azure-functions/functions-scale), [Lambda limits](https://docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html).

## Everyday commands

| To do this | On Azure | On AWS |
| --- | --- | --- |
| Sign in | `az login` | `aws login` |
| Deploy | `func azure functionapp publish NAME` | `scripts/deploy.sh`, or `sam deploy` |
| Watch the logs | `func azure functionapp logstream NAME` | `aws logs tail /resibo/resibo --follow` |
| See what was created | `az resource list -g GROUP` | `aws cloudformation list-stack-resources --stack-name resibo` |
| Delete everything | `az group delete -n GROUP` | `scripts/destroy.sh` |

A **resource group** is a folder for things you made. A **CloudFormation stack** is closer to a Bicep deployment that remembers what it created. Change the template and it works out the difference.

## Exercises

Each one teaches a single idea. The first four work in practice mode.

1. **Read an event.** Add `print(event)` at the top of `read_receipt.handler`, add a receipt, and find the output. That dictionary is all a Lambda function ever gets.
2. **See why repeats must be safe.** In `save_receipt.py`, remove the check for `Status.READY` and run the tests. Read which ones fail and why.
3. **Break one message out of two.** Change `handler` in `save_receipt.py` to raise the error instead of collecting it. Run the tests, then explain what would happen to the good message.
4. **Add a field.** Store the tax amount from Textract (`TAX`). You will touch a migration, the model, the reader, the queue message, the API and the form. That is the whole system in one change.
5. **Cause a failure on AWS.** Send the queue a broken message, then find it in the failed queue about 15 minutes later:

   ```bash
   queue="$(aws cloudformation describe-stack-resource --stack-name resibo \
     --logical-resource-id ResultsQueue --output text \
     --query StackResourceDetail.PhysicalResourceId)"
   aws sqs send-message --queue-url "$queue" --message-body '{"broken": true}'
   ```

6. **Take away a permission.** Remove `textract:AnalyzeExpense` from the template, deploy, add a receipt, and find the `AccessDenied` in the logs. Then put it back.
7. **Add a trigger.** Email yourself a weekly total with a new schedule and Amazon SES. First decide whether the function belongs inside or outside the private network, and why.
