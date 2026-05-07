# ADR-0002: Add Cross-Account Support for CloudWatch Metrics and Alarms

## Status

Accepted

## Context

The cloudwatch-mcp-server already supports cross-account log querying via the Logs tools
(using `log_group_identifiers` with ARNs from source accounts and the `account_identifiers`/
`include_linked_accounts` parameters in `describe_log_groups`). However, the Metrics and
Alarms tools lack equivalent cross-account capabilities.

AWS CloudWatch supports cross-account observability through the Observability Access Manager
(OAM). When a monitoring account is linked to source accounts via OAM, the monitoring account
can query metrics from source accounts by specifying the `AccountId` field in
`MetricDataQuery` requests. For alarms, OAM automatically surfaces alarms from linked source
accounts when using `describe_alarms` from the monitoring account.

## Decision

We will add cross-account support to the Metrics and Alarms tools using the OAM pattern:

### Metrics Tools

1. Add an optional `account_id` parameter to `get_metric_data` and `analyze_metric`.
2. When `account_id` is provided, include it as `AccountId` in the `MetricDataQuery` sent
   to the CloudWatch API.
3. The `get_metric_metadata` tool does not need this parameter since it uses local metadata
   only (no AWS API calls).

### Alarms Tools

1. Update the `get_active_alarms` and `get_alarm_history` tool descriptions to document that
   cross-account alarm visibility is automatically provided through OAM when the current
   account is configured as a monitoring account.
2. No code changes are needed for alarms since OAM handles cross-account alarm visibility
   transparently at the API level.

## Consequences

- Users with OAM configured can query metrics from source accounts by providing the
  `account_id` parameter.
- The parameter is optional and backward-compatible; existing single-account usage is
  unaffected.
- Follows the same cross-account pattern already established by the Logs tools in this server.
- Alarms tools get documentation clarity about OAM-based cross-account support without
  requiring code changes.
