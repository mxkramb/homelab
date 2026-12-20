# 0007: Prometheus for metrics

- Status: accepted
- Date: 2026-12-19

## Context

Monitoring across the whole stack, alerts to Telegram. Little RAM on the nodes.

## Options

- kube-prometheus-stack (Prometheus, Alertmanager, Grafana), CNCF graduated
- VictoriaMetrics (less RAM, not a CNCF project)

## Decision

kube-prometheus-stack, lean: 7 days retention, 60 s scrape interval, unneeded metrics dropped. OpenTelemetry once traces are added. No log storage for now.

## Consequences

About 1.3 GB RAM. Switching to VictoriaMetrics stays possible because it understands the Prometheus operator objects.
