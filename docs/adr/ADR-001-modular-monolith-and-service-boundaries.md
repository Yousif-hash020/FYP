# ADR-001: Modular core with isolated media and compute services

- Status: Accepted for implementation
- Date: 2026-10-10
- Decision owners: Platform Architecture

## Context

The product requires strongly consistent exam/attempt/review workflows as well as resource-isolated media, recording, inference, and asynchronous processing. The development machine is constrained and there is no paid-cloud budget.

## Decision

Use a FastAPI modular monolith for transactional domains. Use independently deployable services only for media, recording, AI inference, temporal rules, event delivery, and session intelligence. PostgreSQL is authoritative; Redis is ephemeral; RabbitMQ carries retryable durable work through an outbox pattern introduced with the first asynchronous domain. Live media uses LiveKit/TURN rather than REST or Socket.IO frame relays.

The imported frontend is preserved under `apps/web`; all new service access goes through typed adapters. Legacy direct API calls are disabled by default until their owning sprint replaces them.

## Consequences

This reduces deployment and transaction complexity while retaining compute isolation. Domain boundaries require contracts and tests. Production infrastructure remains a later, approval-gated concern. Container image digests will be locked after builds are executable and verified; unverified digests are never invented.

