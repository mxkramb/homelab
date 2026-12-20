# 0005: Gateway API with Envoy Gateway instead of Ingress

- Status: accepted
- Date: 2026-12-19

## Context

The Ingress API is frozen, ingress-nginx has been retired since March 2026. Gateway API has been stable since v1.0 (October 2023) and is the successor. UIs without their own login need OIDC protection.

## Options

- Envoy Gateway (part of Envoy, CNCF graduated)
- Istio (graduated) with Gateway API
- Traefik (not a CNCF project)

## Decision

Envoy Gateway, Gateway API objects only, no Ingress objects. The Traefik bundled with k3s is disabled. UIs without their own login are protected by a `SecurityPolicy` with OIDC.

## Consequences

Istio as a mesh remains a later stage; on two 8 GB nodes it mostly costs RAM.

## Sources

- [Kubernetes blog: Ingress NGINX retirement](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/), retrieved 2026-12-16
