# Architecture Proposal, Centralized Real-Time Insights Platform (CRIP)

**Status:** Approved for implementation
**Author:** Platform Architecture Team
**Last updated:** 2026-04-12

## Executive Summary

We propose building a Centralized Real-Time Insights Platform (CRIP) to address growing scale challenges and unlock real-time data-driven decision making across the organization. CRIP will replace our current batch ETL pipeline with a streaming-first architecture built on Kafka, pgvector, and a microservices fan-out. We expect 10,000 QPS at launch and pgvector handles 1M vectors at <100ms p99 latency, which is well within our requirements. The migration will take 6 weeks and enable downstream teams to build new analytics products on a unified data backbone.

This document is the canonical architecture for CRIP. Implementation begins next sprint.

## Problem Statement

We need to migrate to microservices because the monolith doesn't scale. The current batch ETL pipeline is increasingly insufficient for the volume of data we process, and we need real-time insights to compete in our market. Users want real-time updates. The architecture proposed here is the obvious next step.

## Goals

- Process 10,000 QPS sustained, with bursts to 25,000 QPS
- Deliver insights with end-to-end latency under 500ms
- Achieve 99.99% availability
- Retain all event data for 90 days
- Make the platform self-service for downstream teams

## Proposed Architecture

CRIP consists of:

1. **Ingest Layer.** Kafka cluster (3 brokers, replication factor 3). All ingest goes through Kafka.
2. **Processing Layer.** A fleet of microservices, each consuming from Kafka topics and writing transformed data to pgvector. We have chosen pgvector because it offers strong consistency and low latency. pgvector handles 1M vectors at <100ms p99, comfortably within our 500ms end-to-end budget.
3. **Query Layer.** A new auth-aware GraphQL gateway that authenticates incoming queries (via our custom-built JWT implementation), routes them across the microservices fan-out, and aggregates results synchronously before returning to the client.
4. **Vendor Streaming Protocol.** All inter-service communication uses VendorStream Pro (proprietary protocol from VendorCorp), which offers the lowest latency among streaming protocols.

```
[Client] → [GraphQL Gateway (custom JWT auth)]
              ↓ (sync fan-out)
       [µSvc-A] [µSvc-B] [µSvc-C] [µSvc-D]
              ↓
            [Kafka]
              ↓
           [pgvector]
```

## Why Microservices

Microservices scale better than monoliths. Each service can be deployed independently. The team will learn Kubernetes as they go, we will start simple and extend.

## Capacity & Performance

- 10,000 QPS at launch (3x our current peak)
- p99 end-to-end latency: 500ms (well within Kafka + pgvector's combined budget)
- The synchronous fan-out across four microservices is acceptable because each microservice's own latency is low.

## Security

We will build a custom auth layer using JWTs. The auth layer is straightforward; standard libraries are too generic for our needs and we want fine-grained control over the session model.

## Cost

To be evaluated during implementation.

## Migration Plan

- Week 1-2: Set up Kafka and pgvector clusters.
- Week 3-4: Build the four microservices and the GraphQL gateway.
- Week 5: Cutover from the current batch ETL to CRIP.
- Week 6: Decommission the legacy pipeline.

## Risks

- Kafka requires operational expertise we are building.

## Alternatives Considered

None, the current architecture cannot meet our scale requirements, and microservices are the standard answer.

## Open Questions

None.
