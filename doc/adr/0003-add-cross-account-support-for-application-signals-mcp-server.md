---
number: 3
title: Add cross-account support for Application Signals MCP Server
status: proposed
date: 2026-05-07
---

# Add cross-account support for Application Signals MCP Server

## Context and Problem Statement

The `cloudwatch-applicationsignals-mcp-server` currently operates in single-account mode for Traces (X-Ray), Services, and most SLO operations. While `list_service_level_objectives` already passes `IncludeLinkedAccounts=True` to the Application Signals API, the trace and service discovery tools have no cross-account support. Users with multi-account architectures cannot get a unified view of distributed traces that span accounts, discover services running in linked accounts, or correlate SLO data with traces from source accounts.

How should the `cloudwatch-applicationsignals-mcp-server` expose cross-account querying for Traces, Services, and SLOs, given the varying levels of API support across X-Ray, Application Signals, and CloudWatch Logs?

## Decision Drivers

* SLOs already partially support cross-account via `IncludeLinkedAccounts` — extend this pattern to other tools
* X-Ray `GetTraceSummaries` does not have a native `includeLinkedAccounts` parameter, but X-Ray supports cross-account trace collection via OAM
* Application Signals `ListServices` does not expose an `IncludeLinkedAccounts` parameter in the current API
* The transaction search feature (`search_transaction_spans`) queries a specific CloudWatch Logs log group (`aws/spans`) which is account-scoped
* The server uses module-level singleton boto3 clients (`aws_clients.py`) with no dynamic account switching
* Consistency with how `cloudwatch-mcp-server` handles cross-account (OAM-based)

## Considered Options

* Option 1: Leverage OAM for X-Ray traces and add `IncludeLinkedAccounts` where API-supported
* Option 2: Implement STS AssumeRole-based multi-account client factory
* Option 3: Do nothing — keep single-account scope

## Decision Outcome

Chosen option: "Option 1: Leverage OAM for X-Ray traces and add `IncludeLinkedAccounts` where API-supported", because it follows the AWS-recommended observability cross-account pattern, requires minimal architectural changes to the client layer, and extends the pattern already established in the SLO tools.

### Consequences

* Good, because it provides cross-account trace visibility through OAM without credential management
* Good, because it extends the existing `IncludeLinkedAccounts` pattern already used in SLO tools to services where supported
* Good, because it maintains architectural simplicity (no STS sessions, no client factories)
* Bad, because X-Ray cross-account via OAM is implicit — traces from linked accounts appear automatically when OAM is configured, with no API-level toggle
* Bad, because `ListServices` may not yet support `IncludeLinkedAccounts` in the current API version, limiting service discovery to the monitoring account
* Bad, because transaction search via CloudWatch Logs (`aws/spans`) remains single-account unless log group ARNs from linked accounts are explicitly provided

### Confirmation

* Integration tests verifying X-Ray trace summaries include traces from linked accounts when OAM is configured
* Verify `IncludeLinkedAccounts` parameter is accepted by the Application Signals API for service listing (may require API version check)
* End-to-end test with OAM sink/link setup confirming cross-account trace correlation

## Pros and Cons of the Options

### Option 1: Leverage OAM for X-Ray traces and add `IncludeLinkedAccounts` where API-supported

For Traces: document that cross-account trace visibility is automatic via OAM when the monitoring account has an OAM sink with `xray:trace` telemetry type linked. For Services: add `IncludeLinkedAccounts` parameter to `list_services` if the API supports it. For SLOs: ensure all SLO tools consistently pass `IncludeLinkedAccounts`. For transaction search: add optional `log_group_identifiers` parameter accepting ARNs from linked accounts.

* Good, because OAM is the AWS-recommended pattern for cross-account observability
* Good, because X-Ray already aggregates traces from linked accounts in the monitoring account via OAM — no code change needed for basic trace queries
* Good, because SLO tools already demonstrate the `IncludeLinkedAccounts` pattern
* Neutral, because service discovery cross-account depends on API support that may not yet be available
* Bad, because transaction search requires explicit log group ARNs from linked accounts (similar to how Logs Insights works in `cloudwatch-mcp-server`)

### Option 2: Implement STS AssumeRole-based multi-account client factory

Replace the module-level singleton clients in `aws_clients.py` with a factory that can create clients for arbitrary accounts via STS AssumeRole. Add `account_id` parameter to all tools.

* Good, because it provides explicit per-account targeting regardless of OAM configuration
* Good, because it works for all API calls including those without native cross-account support
* Bad, because it requires significant refactoring of `aws_clients.py` (currently module-level singletons)
* Bad, because it introduces IAM role management complexity (trust policies in every source account)
* Bad, because it adds latency (STS call per request or session caching logic)
* Bad, because it diverges from the OAM pattern used elsewhere in the AWS MCP ecosystem
* Bad, because credential lifecycle management (expiry, refresh) adds error surface area

### Option 3: Do nothing — keep single-account scope

Leave all tools as single-account. Users must run separate MCP server instances per account.

* Good, because no implementation effort
* Bad, because it creates an inconsistent experience (SLOs partially support cross-account, but traces and services do not)
* Bad, because distributed traces spanning accounts are invisible without manual correlation
* Bad, because it forces users to manage multiple server instances for unified observability

## More Information

### Implementation Details for Option 1

**Trace tools (`trace_tools.py`):**

1. Document that `get_trace_summaries` automatically returns traces from linked accounts when OAM is configured with `xray:trace` telemetry type
2. For `search_transaction_spans`: add optional `log_group_identifiers` parameter (list of full ARNs) to enable querying `aws/spans` log groups in linked accounts:
   ```python
   logs_client.start_query(
       logGroupIdentifiers=[
           "arn:aws:logs:us-east-1:111111111111:log-group:aws/spans",
           "arn:aws:logs:us-east-1:222222222222:log-group:aws/spans"
       ],
       ...
   )
   ```

**Service tools (`service_tools.py`):**

1. Add `include_linked_accounts: bool = True` parameter to `list_services` and pass to API if supported
2. For `get_service` and `list_service_operations`: add optional `account_id` parameter to specify the owning account when querying a service from a linked account (via the `AwsAccountId` key attribute already supported in audit APIs)

**SLO tools (`slo_tools.py`):**

1. Ensure `IncludeLinkedAccounts=True` is consistently passed in all SLO listing operations (already partially done)
2. Add `include_linked_accounts` as an explicit tool parameter (default `True`) so users can opt out if needed

**Client layer (`aws_clients.py`):**

1. No changes to core client creation — OAM handles cross-account at the AWS service level
2. Optionally add a helper to construct log group ARNs for linked accounts given account IDs

**Prerequisites:**
- AWS OAM sink configured in the monitoring account
- OAM links established from source accounts with appropriate telemetry types: `xray:trace`, `applicationsignals:service`
- For transaction search: CloudWatch Logs cross-account access via OAM with `logs:log-group` telemetry type
