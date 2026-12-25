# Resibo

**Take a photo of a receipt. Resibo reads it, files it, and shows where your money went this month.**

*Resibo* is the Filipino word for receipt.

![The Resibo app. On the left, the month's spending laid out like a long paper receipt. On the right, a list of receipts.](docs/images/app.png)

White receipts are done, yellow ones are being read, and pink ones need your help.

Resibo is also a learning project. It is a small but complete example of how to build with **AWS Lambda**, written for someone who already knows **Azure Functions**.

## Where to start

| If you are... | Read this |
| --- | --- |
| Curious, and not technical | [How it works, in plain words](#how-it-works-in-plain-words), then [the glossary](#glossary) |
| Ready to try it | [Try it on your own computer](#try-it-on-your-own-computer). It is free and needs no AWS account |
| Putting it online | [Put it on AWS](#put-it-on-aws) and [What it costs](#what-it-costs) |
| Coming from Azure | [From Azure to AWS](#from-azure-to-aws), then the longer [side-by-side guide](docs/AZURE_TO_AWS.md) |
| Reading the code | [The full picture](#the-full-picture) and [Where everything is](#where-everything-is) |

---

## How it works, in plain words

Imagine a small office that files your receipts for you.

![Six steps: you take a photo, a cupboard keeps it, a reader finds the details, a tray holds the result, a clerk writes it in the ledger, and you see where your money went.](docs/images/1-big-picture.svg)

1. **You** hand over a photo of a receipt.
2. It goes into a **safe cupboard**.
3. A **reader** looks at the photo and notes the shop, the date and the total.
4. The note goes into a **tray**. If ten arrive at once, they wait here and none get lost.
5. A **clerk** takes notes from the tray and writes them in the **ledger**.
6. **You** open the app and see your spending added up.

The reader and the clerk are unusual workers. They aren't sitting in the office all day. They appear when there is something to do, do that one job, and leave. **You pay only for the seconds they work.**

That is what AWS Lambda does. Each worker is a small program called a *function*, and AWS runs it only when something happens. People call this *serverless*. There are still servers, but looking after them is Amazon's job and not yours.

### What does each thing do?

| In the office | On AWS | Its job |
| --- | --- | --- |
| The shop window | CloudFront and S3 | Shows the website |
| The front door guard | Cognito and API Gateway | Checks who you are |
| The cupboard | S3 | Keeps the photos |
| The workers | **Lambda** | Do the work, one small job each |
| The reader's glasses | Textract | Finds text in a photo |
| The tray | SQS | Holds work until someone is free |
| The ledger | RDS PostgreSQL | Remembers everything |
| The alarm clock | EventBridge Scheduler | Wakes the cleaner every night |

---

## Try it on your own computer

This is **practice mode**. It is free, and nothing leaves your computer. The real functions run, with stand-ins for the AWS services. The one thing it can't do is read your photos, because that part only exists on AWS. It makes up a shop and a total instead.

1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and start it.
2. Open a terminal in this folder and run:

   ```bash
   docker compose up --build
   ```

3. Open <http://localhost:5173> and add any JPG or PNG.

To stop, press `Ctrl+C`. To erase the practice data too, run `docker compose down --volumes`.

**See the functions at work.** Open a receipt and choose *What happened behind the scenes*. It lists each Lambda function that touched it, what started it, and what you would use on Azure.

![A receipt opened in the app, with a timeline of the three functions that handled it.](docs/images/behind-the-scenes.png)

<details>
<summary>Run it without Docker</summary>

You need Python 3.13, Node.js 22 or newer, and PostgreSQL.

```bash
# Once: create the database user and the databases
createuser --createdb --login --pwprompt resibo      # choose "resibo" as the password
createdb --owner resibo resibo

# Terminal 1: the backend
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements-dev.txt
cd backend/src && uvicorn resibo.local:app --reload

# Terminal 2: the website
cd frontend && npm install && npm run dev
```

</details>

---

## Put it on AWS

> **This costs money.** Expect about $22 a month while it is running, unless you have free credits. Read [What it costs](#what-it-costs) first, and [remove it](#remove-it-from-aws) when you have finished.

### What you need

- An AWS account
- The [AWS CLI](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html), signed in to that account. Run `aws login`, or `aws configure` if your version is older. Check with `aws sts get-caller-identity`
- The [SAM CLI](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html), which builds and deploys Lambda projects
- Python 3.13 and Node.js 22 or newer
- On Windows, run the commands inside [WSL](https://learn.microsoft.com/windows/wsl/install)

### Do it

```bash
scripts/deploy.sh                      # 10 to 20 minutes the first time, mostly the database
scripts/add-user.sh you@example.com    # invites you by email
```

The first command ends by printing your web address. The invitation email has a temporary password.

![The deployment script fetches certificates, builds everything, updates the tables, builds the website and uploads it.](docs/images/7-deployment.svg)

Changed some code? Run `scripts/deploy.sh` again. It updates only what is different.

It uses the Singapore region. To choose another, set it before every command, as in `AWS_REGION=us-east-1 scripts/deploy.sh`. The region must [offer Textract](https://docs.aws.amazon.com/general/latest/gr/textract.html).

### What it costs

Estimates in US dollars for Singapore, December 2026. Prices change, so check the [AWS calculator](https://calculator.aws/).

| Part | Cost | When you pay |
| --- | --- | --- |
| PostgreSQL database (`db.t4g.micro`, 20 GB) | About $21 a month | **All the time, even if nobody uses it** |
| Stored database password | About $0.40 a month | All the time |
| Reading a receipt with Textract | About $0.01 each | Per receipt |
| Lambda, API Gateway, S3, SQS, Cognito, CloudFront | Close to $0 at this size | Per use |

- **New to AWS?** New accounts get [$100 in credits, and can earn up to $100 more](https://aws.amazon.com/free/).
- **Set an alarm.** Create a [budget](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-create.html) of $5 so that AWS emails you before a surprise.
- **Taking a break?** You can stop the database in the RDS console. AWS starts it again after 7 days.

### Remove it from AWS

```bash
scripts/destroy.sh
```

This deletes **everything**, including every receipt, and asks you to confirm first. The cost stops once it finishes.

---

## The full picture

Yellow boxes are code in this project. White boxes are ready-made AWS services.

![The architecture. Your browser talks to four AWS services. Six Lambda functions do the work. Four of them sit in a private network with the database.](docs/images/2-architecture.svg)

### The six functions

| | Function | What starts it | What it does | On Azure |
| --- | --- | --- | --- | --- |
| 1 | [`api`](backend/src/resibo/functions/api.py) | A web request | Runs the FastAPI app | HTTP trigger |
| 2 | [`read_receipt`](backend/src/resibo/functions/read_receipt.py) | A new file | Reads the photo | Blob trigger |
| 3 | [`save_receipt`](backend/src/resibo/functions/save_receipt.py) | A queue message | Saves what was read | Queue trigger |
| 4 | [`clean_up`](backend/src/resibo/functions/clean_up.py) | A nightly clock | Marks abandoned uploads as failed | Timer trigger |
| 5 | [`migrate`](backend/src/resibo/functions/migrate.py) | Function 6 | Creates and updates the tables | |
| 6 | [`start_migration`](backend/src/resibo/functions/start_migration.py) | A deployment | Fetches the admin password, starts function 5 | |

### Why are some functions inside the private network and some outside?

This is the idea most worth understanding in the whole project.

- The database is **inside** a private network, so nobody on the internet can reach it.
- A function placed inside can reach the database, but it **loses its way out**. It can't call Textract or Secrets Manager.
- The usual fix is a *NAT gateway*, a paid exit door that costs more per month than this whole database.

Resibo avoids that cost by giving each function one side to work on. `read_receipt` stays outside and talks to Textract. `save_receipt` stays inside and talks to the database. The **queue** passes work between them, because AWS itself delivers the messages to a function wherever it is.

Two other things keep working inside without an exit. Signing an upload link or a database login is plain arithmetic, with no network call. Deleting a photo uses a free private door to S3, called a *gateway endpoint*.

### What happens when you add a receipt

![Thirteen steps, from choosing a file to seeing the finished receipt.](docs/images/3-upload-step-by-step.png)

### The life of a receipt

![A receipt starts as "reading", and becomes "ready" or "failed". A failed one becomes ready when you type the details in.](docs/images/5-receipt-status.png)

### What if something goes wrong?

| Problem | What happens |
| --- | --- |
| The photo is unreadable | The receipt turns pink and says why. You can type the details in |
| Textract is briefly down or busy | The function tries again. After 3 tries, the event goes to the *failed queue*, and `clean_up` marks the receipt as failed that night |
| The database is briefly down | The message returns to the queue. After 5 tries, it goes to the *failed queue* |
| The same message arrives twice | The second one is ignored |
| You close the tab during an upload | `clean_up` marks the receipt as failed that night |
| You edit a receipt while it is being read | Your version wins |

### How your data is protected

- **Sign-in** happens on Amazon's page. The app never sees your password.
- **Your receipts are yours.** Every database query is limited to the person signed in.
- **Photos are private.** Each link to one works for 5 minutes.
- **There is no database password in the code or settings.** Functions prove who they are with a login that lasts 15 minutes, and that login can't change or delete tables.
- **Each function has only the permissions it needs.** For example, only `read_receipt` can call Textract.
- **Only people you invite can sign in**, so strangers can't run up your bill.

### The database

![Two tables. Each receipt has a timeline of events.](docs/images/6-database.png)

---

## From Azure to AWS

![The four Azure Functions triggers, their AWS counterparts, and the file that uses each one.](docs/images/4-azure-to-aws.svg)

| On Azure | On AWS | In this project |
| --- | --- | --- |
| Azure Functions | Lambda | `backend/src/resibo/functions/` |
| API Management, or the built-in HTTP trigger | API Gateway | `Api` in `infra/template.yaml` |
| Blob Storage and SAS links | S3 and presigned links | `adapters/storage.py` |
| Queue Storage or Service Bus | SQS | `adapters/queue.py` |
| AI Document Intelligence | Textract | `adapters/receipt_reader.py` |
| Database for PostgreSQL | RDS for PostgreSQL | `Database` in `infra/template.yaml` |
| Managed identity | IAM role | `Policies` in `infra/template.yaml` |
| Key Vault | Secrets Manager | `functions/start_migration.py` |
| Entra External ID | Cognito | `frontend/src/auth.ts` |
| Static Web Apps or Front Door | S3 and CloudFront | `Website` in `infra/template.yaml` |
| Application Insights and Log Analytics | CloudWatch | `Logs` in `infra/template.yaml` |
| Virtual Network | VPC | `Network` in `infra/template.yaml` |
| Bicep and `func` | CloudFormation and SAM | `infra/template.yaml` |

**The biggest change in habit:** on Azure, several functions live together in one Function App, and share its plan, settings and identity. On AWS, **every function stands alone** with its own memory, time limit and permissions.

The [side-by-side guide](docs/AZURE_TO_AWS.md) has the code for each trigger on both clouds, the differences that catch people out, and exercises to try.

---

## Where everything is

```text
resibo/
├── backend/
│   ├── src/                     Everything here is sent to Lambda
│   │   ├── resibo/
│   │   │   ├── functions/       The six Lambda functions. Start reading here
│   │   │   ├── adapters/        S3, SQS and Textract, each with a stand-in for practice mode
│   │   │   ├── api.py           The web API (FastAPI)
│   │   │   ├── models.py        The database tables
│   │   │   ├── db.py            Connecting to PostgreSQL without a password
│   │   │   └── local.py         Practice mode
│   │   └── migrations/          Changes to the tables, in order
│   └── tests/
├── frontend/src/                The website (React and TypeScript)
├── infra/template.yaml          Every AWS resource, with comments
├── scripts/                     deploy, add-user, destroy
└── docs/                        The Azure guide and the diagrams
```

### Run the tests

The backend tests need PostgreSQL. AWS is imitated, so they cost nothing.

```bash
docker compose up -d database
docker compose exec database createdb -U resibo resibo_test     # once

python3.13 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements-dev.txt
(cd backend && pytest)
(cd frontend && npm install && npm test)
```

GitHub runs the same checks on every push. See [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

---

## When something doesn't work

| What you see | What to do |
| --- | --- |
| `port is already allocated` | Another program is using port 5173, 8000 or 5432. Stop it and try again |
| `Unable to locate credentials` from `sam` | Run `eval "$(aws configure export-credentials --format env)"`, then try again |
| `Missing tool: sam` | Install what is listed under [What you need](#what-you-need) |
| A receipt stays yellow on AWS | Run `aws logs tail /resibo/resibo --since 10m --follow` and look for an error |
| The deployment fails and says `ROLLBACK_COMPLETE` | Open CloudFormation in the AWS console and read the first red event. Delete the stack, then deploy again |
| Textract says `SubscriptionRequiredException` | Your AWS account isn't fully activated yet. Finish sign-up and check that a payment method is set |
| The first page load is slow | This is a *cold start*. AWS is starting a function that hadn't run for a while. The next one is quick |

## Limits to know about

- **One currency.** Amounts are treated as Philippine pesos, and a receipt in another currency isn't converted. To change it, add `--parameter-overrides Currency=USD` to the `sam deploy` line in `scripts/deploy.sh`.
- **Printed receipts in English work best.** Always check the total.
- **Dates like 03/04/2026 are read as March 4.**
- **iPhone photos in HEIC format** can't be read. Use JPG or PNG.
- **One small database, with no standby.** That is fine for learning and a few people. For real customers, add a standby (Multi-AZ), keep backups for longer, and put RDS Proxy in front.

## Glossary

| Word | Meaning |
| --- | --- |
| **API** | The way the website asks the backend for things |
| **AWS** | Amazon Web Services: computers and tools you rent from Amazon |
| **Bucket** | A folder in Amazon's file storage, S3 |
| **Cold start** | The short wait while AWS starts a function that hasn't run for a while |
| **Deploy** | To put your code online |
| **Event** | Something that happened, such as "a file arrived" |
| **Function** | A small program that does one job |
| **Lambda** | The AWS service that runs functions only when they are needed |
| **Migration** | A recorded change to the database tables |
| **Queue** | A waiting line for work |
| **Region** | The part of the world where Amazon's computers are |
| **Serverless** | You write the code, and someone else looks after the servers |
| **Stack** | Everything AWS created for one project, managed as one thing |
| **Trigger** | What makes a function start |
| **VPC** | A private network that the internet can't enter |
