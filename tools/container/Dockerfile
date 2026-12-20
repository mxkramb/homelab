# Tool image: every tool for this repo, so nothing is installed on the host (ADR 0009).
# Base pinned by digest, tools at fixed versions (ADR 0004); Renovate bumps both.
# sops and age are built from source; the Go checksum database verifies the modules.
FROM docker.io/library/golang:1.27.5-trixie@sha256:9e90ede802d84ae4c908cea5ebd9751386bd5c925d94e51c45b38844341e4e50

# age 1.3 or later for post-quantum keys (ADR 0003)
ARG AGE_VERSION=v1.4.0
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

# Ansible reads *.sops.yaml vars files through this collection (ADR 0003)
ARG COMMUNITY_SOPS_VERSION=2.5.2
RUN ansible-galaxy collection install --no-cache -p /usr/share/ansible/collections "community.sops:==${COMMUNITY_SOPS_VERSION}"

# The repo is mounted at /repo and owned by a different user than in the container
RUN git config --system safe.directory /repo
WORKDIR /repo

# tools/wz runs as the calling uid, which has no passwd entry here; ssh needs one
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
