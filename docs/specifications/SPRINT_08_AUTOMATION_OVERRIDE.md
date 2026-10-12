# Sprint 08 automated acceptance instruction

On 2026-10-12 the user instructed:

> no manual testing create the positive and negative cases and test them by your self you have full authroziation

This later instruction replaces the earlier requirement to request human native-permission observations before local Sprint 08 software acceptance. Codex must create and execute positive and negative tests itself. Historical human observations remain evidence; missing human observations are not invented or converted to PASS.

The acceptance basis is the complete automated software, security and integration gates plus the automated capture matrix. The controlled-device Chromium suite must call actual browser media APIs and actual PostgreSQL/API/SFU services. Browser permission overrides, synthetic device drivers, deliberate transport faults and synthetic test-tab selection must be disclosed. JavaScript observation wrappers must delegate unchanged constraints and outcomes to the native implementation.

Automated software acceptance does not attest to physical cameras/microphones, OS indicators, actual Android/iOS hardware, institutional deployment, capacity or AI readiness. These remain explicitly scoped limitations; no further manual test input is requested under this instruction.

The original [authoritative handover](NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md) remains byte-for-byte preserved. The [automated matrix](../runbooks/capture-automated-cases.md) records execution and acceptance evidence separately from the [historical human matrix](../runbooks/capture-permissions.md).
