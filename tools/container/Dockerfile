# Tool image: every tool for this repo, so nothing is installed on the host (ADR 0009).
# Base pinned by digest, tools at fixed versions (ADR 0004); Renovate bumps both.
# sops and age are built from source; the Go checksum database verifies the modules.
FROM docker.io/library/golang:1.27.5-trixie@sha256:9e90ede802d84ae4c908cea5ebd9751386bd5c925d94e51c45b38844341e4e50

# age 1.3 or later for post-quantum keys (ADR 0003)
# renovate: datasource=go depName=filippo.io/age
ARG AGE_VERSION=v1.4.0
# renovate: datasource=go depName=github.com/getsops/sops/v3
ARG SOPS_VERSION=v3.13.3
RUN GOBIN=/usr/local/bin go install "filippo.io/age/cmd/...@${AGE_VERSION}" \
 && GOBIN=/usr/local/bin go install "github.com/getsops/sops/v3/cmd/sops@${SOPS_VERSION}" \
 && rm -rf /root/go /root/.cache

RUN apt-get update \
 && apt-get install -y --no-install-recommends python3-venv openssh-client \
    xz-utils fdisk mtools dosfstools e2fsprogs libnss-wrapper \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/requirements.txt
RUN python3 -m venv /opt/venv \
 && /opt/venv/bin/pip install --no-cache-dir -r /tmp/requirements.txt
ENV PATH=/opt/venv/bin:$PATH

# Ansible collections (community.sops, k3s-ansible), pinned in requirements.yml
COPY requirements.yml /tmp/requirements.yml
RUN ansible-galaxy collection install --no-cache -p /usr/share/ansible/collections -r /tmp/requirements.yml

# Kubernetes tools for rendering and checking gitops/ (CI, Argo CD bootstrap). No cluster
# access from here: the kubeconfig stays on the node. Each download checked against the
# release's checksum file.
ARG TARGETARCH
# renovate: datasource=github-releases depName=helm/helm
ARG HELM_VERSION=v4.3.3
# renovate: datasource=github-releases depName=kubernetes-sigs/kustomize extractVersion=^kustomize/(?<version>.+)$
ARG KUSTOMIZE_VERSION=v5.8.3
# renovate: datasource=github-releases depName=viaduct-ai/kustomize-sops
ARG KSOPS_VERSION=v4.5.1
# renovate: datasource=github-releases depName=yannh/kubeconform
ARG KUBECONFORM_VERSION=v0.8.0
RUN set -eu; cd /tmp; a="${TARGETARCH:-amd64}"; ka=$([ "$a" = amd64 ] && echo x86_64 || echo "$a") \
 && curl -fsSLO "https://get.helm.sh/helm-${HELM_VERSION}-linux-${a}.tar.gz" \
 && echo "$(curl -fsSL "https://get.helm.sh/helm-${HELM_VERSION}-linux-${a}.tar.gz.sha256sum")" | sha256sum -c - \
 && tar -xzf "helm-${HELM_VERSION}-linux-${a}.tar.gz" --strip-components=1 -C /usr/local/bin "linux-${a}/helm" \
 && f="kustomize_${KUSTOMIZE_VERSION}_linux_${a}.tar.gz"; u="https://github.com/kubernetes-sigs/kustomize/releases/download/kustomize%2F${KUSTOMIZE_VERSION}" \
 && curl -fsSLO "$u/$f" && curl -fsSL "$u/checksums.txt" | grep " $f\$" | sha256sum -c - && tar -xzf "$f" -C /usr/local/bin kustomize \
 && f="ksops_${KSOPS_VERSION#v}_Linux_${ka}.tar.gz"; u="https://github.com/viaduct-ai/kustomize-sops/releases/download/${KSOPS_VERSION}" \
 && curl -fsSLO "$u/$f" && curl -fsSL "$u/checksums.txt" | grep " $f\$" | sha256sum -c - && tar -xzf "$f" -C /usr/local/bin ksops \
 && f="kubeconform-linux-${a}.tar.gz"; u="https://github.com/yannh/kubeconform/releases/download/${KUBECONFORM_VERSION}" \
 && curl -fsSLO "$u/$f" && curl -fsSL "$u/CHECKSUMS" | grep "  $f\$" | sha256sum -c - && tar -xzf "$f" -C /usr/local/bin kubeconform \
 && rm -f /tmp/*.tar.gz && helm version --short && kustomize version && kubeconform -v

# Scanners for CI and local use (ADR 0008): gitleaks over the whole history, OSV-Scanner for
# dependencies and images. Each download checked against the release's checksum file.
# renovate: datasource=github-releases depName=gitleaks/gitleaks
ARG GITLEAKS_VERSION=v8.30.1
# renovate: datasource=github-releases depName=google/osv-scanner
ARG OSV_SCANNER_VERSION=v2.8.0
RUN set -eu; cd /tmp; a="${TARGETARCH:-amd64}"; ga=$([ "$a" = amd64 ] && echo x64 || echo "$a") \
 && v="${GITLEAKS_VERSION#v}"; f="gitleaks_${v}_linux_${ga}.tar.gz"; u="https://github.com/gitleaks/gitleaks/releases/download/${GITLEAKS_VERSION}" \
 && curl -fsSLO "$u/$f" && curl -fsSL "$u/gitleaks_${v}_checksums.txt" | grep "  $f\$" | sha256sum -c - && tar -xzf "$f" -C /usr/local/bin gitleaks \
 && f="osv-scanner_linux_${a}"; u="https://github.com/google/osv-scanner/releases/download/${OSV_SCANNER_VERSION}" \
 && curl -fsSLO "$u/$f" && curl -fsSL "$u/osv-scanner_SHA256SUMS" | grep "  $f\$" | sha256sum -c - \
 && install -m 0755 "$f" /usr/local/bin/osv-scanner \
 && rm -f /tmp/*.tar.gz "/tmp/$f" && gitleaks version && osv-scanner --version | head -1

# The repo is mounted at /repo and owned by a different user than in the container
RUN git config --system safe.directory /repo
WORKDIR /repo

# tools/wz runs as the calling uid, which has no passwd entry here; ssh needs one
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
