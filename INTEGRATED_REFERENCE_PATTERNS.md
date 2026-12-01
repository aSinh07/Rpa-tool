# Integrated Reference Patterns

This demo incorporates open-source architecture patterns rather than copying third-party source code.

## Cisco alert integration pattern

Source: `gve-sw/gve_devnet_webex_controlhub_alerts_servicenow_integration`

Integrated ideas:
- signed webhook ingestion
- external alert normalization
- static alert-to-ticket field mapping
- ServiceNow incident creation
- replay/re-authentication protections

License: Cisco Sample Code License 1.1. Third-party source is not redistributed; our implementation is an independent adapter.

## SnowLibrary pattern

Source: `rosemichaele/SnowLibrary`

Integrated ideas:
- ServiceNow REST query and insert separation
- field validation before insertion
- incident/table API-oriented workflow

License: Apache License 2.0. Third-party source is not copied into this project.

## Product status

These are architectural references for a POC. For real enterprise use, obtain approved APIs, OAuth credentials, PDI or production-instance access, and organizational change approval.
