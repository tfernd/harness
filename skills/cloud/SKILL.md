---
name: cloud
description: Terraform and AWS rules, including what may run against an account. Load before writing or reviewing .tf, .tfvars, Lambda, API Gateway or IAM code, and before any `terraform`, `aws`, `sam` or `cdk` command.
---

# Terraform and AWS

No comments; general rules: `harness:code`. `description` arguments are data and stay.

## Writes are the owner's

- Read first (describe, list, get). Never `plan` or `apply` against a real backend or account (a local plan with no refresh or lock is fine), and never touch a workspace the owner is applying.
- Any create, put, update, delete, invoke, bucket upload or deploy is proposed with the exact command and its effect (resources, region, cost, loss), one copy-paste block each, in run order; the owner runs or approves it.
- The guard may ask before cloud writes and secret reads (`terraform output`, `get-secret-value`, `--with-decryption`, `assume-role`, `get-login-password`, `presign`, `lambda get-function`, `.env`, `~/.aws`, `printenv`): do not rephrase; use `describe-`, `list-` and names.

## Terraform

HashiCorp style (`developer.hashicorp.com/terraform/language/style`) plus:

- Files: `terraform.tf` (versions, providers required), `providers.tf` (default first), `backend.tf`, `main.tf` (or split by domain), `variables.tf`, `outputs.tf` (both alphabetical), `locals.tf` (shared only), `modules/<name>`.
- Snake_case nouns, type not repeated (`aws_instance.web`). Data sources before users. In a resource: `count`/`for_each`, blank line, arguments, blocks, `lifecycle`, `depends_on`. `for_each` for distinct instances, `count` for copies or optional ones.
- No literal that differs between deployments: a variable with `.tfvars`. Order `type`, `description`, `default`, `sensitive`, `validation` (strict needs only); outputs `description`, `value`, `sensitive`. Few locals.
- `sensitive` still lands in state: use `ephemeral` and `*_wo` for secrets.
- Set `required_version`, pin providers, registry modules to major.minor; git modules in shared environments to a tag or SHA (`?ref=`), never a branch.
- Commit `.terraform.lock.hcl` in root configurations only; never state, `.terraform/`, plans, secret `.tfvars` or zips.
- Share across workspaces by `tfe_outputs` or data sources, not full state. Declare apply order (platform before project) if the deploy tool can.
- Copy the nearest sibling module or workspace and the repo's naming. Update the folder's README in the same commit. Update a stale branch from base before pushing.
- Gate: the repo's pre-commit hook; else `terraform version`, `terraform fmt -check -recursive`, `terraform init -backend=false`, `validate`, TFLint if present (else Not proven); `terraform test` for modules in CI.
- `validate` misses plan-time errors (index, attribute) and JSON inside `.tfvars` strings: read empty and `count = 0` paths by hand, `jsondecode` the JSON, say what only a plan proves.

## AWS calls

- `--profile` and `--region` on every call, never the defaults. First `aws sts get-caller-identity`; state account and role. `--output json --no-cli-pager --query` when parsing. No keys in commands or files.
- Lambda: set timeout and memory (defaults 3 s, 128 MB); idempotent on an event id; config from env vars, secrets from Secrets Manager or SSM; JSON logs with the request id.
- API Gateway: stage throttling, auth on every route (justify an open one), named CORS origins, request validation.
- AI gateway calls: connect and read timeouts; retry only 429 and 5xx, capped, jittered, honouring `Retry-After` (AWS SDKs: their `standard` or `adaptive` mode); log the request id; cap tokens and spend.
- IAM: exact actions and ARNs; justify any `*` in the PR.
- SAM, CDK: `sam validate`, or `cdk synth` and `cdk diff`, shown to the owner, who deploys.
