"""Tests for the offline logic of check_manifests.py: python3 -I tools/test_check_manifests.py"""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import check_manifests as cm  # noqa: E402

DIGEST = "@sha256:" + "a" * 64

pod = {
    "kind": "Deployment",
    "spec": {"template": {"spec": {
        "initContainers": [{"name": "init", "image": "busybox:1.37" + DIGEST}],
        "containers": [{"name": "app", "image": "nginx:1.29"}, {"name": "side", "image": "redis:8" + DIGEST}],
    }}},
}
assert cm.unpinned([pod]) == ["nginx:1.29"], cm.unpinned([pod])
assert cm.unpinned([{"image": "x@sha256:abc"}]) == ["x@sha256:abc"], "short digest counts as unpinned"
assert cm.unpinned([{"spec": {"image": {"repository": "x"}}}]) == [], "only string values are images"
assert cm.documents("kind: X\nenum:\n  - =\n  - '!='\n") == [{"kind": "X", "enum": ["=", "!="]}], "bare = is a string"
assert cm.unpinned([{"volumes": [{"name": "v", "image": {"reference": "data:1"}}]}]) == ["data:1"], "image volumes count"

app = {
    "kind": "Application",
    "metadata": {"name": "argocd"},
    "spec": {
        "destination": {"namespace": "argocd"},
        "sources": [
            {"repoURL": "https://charts.example", "chart": "argo-cd", "targetRevision": "1.2.3",
             "helm": {"valueFiles": ["$values/gitops/x/values.yaml"]}},
            {"repoURL": "git@example:repo.git", "targetRevision": "main", "ref": "values"},
            {"repoURL": "git@example:repo.git", "targetRevision": "main", "path": "gitops/x"},
        ],
    },
}
app["spec"]["sources"][0]["helm"]["valueFiles"].append("$private/gitops/x/values.yaml")
(src,) = list(cm.chart_sources(app))
assert src["name"] == "argocd" and src["chart"] == "argo-cd" and src["version"] == "1.2.3"
assert src["namespace"] == "argocd" and src["values"] == [cm.ROOT / "gitops/x/values.yaml"], "private values skipped"

assert cm.chart_args({"repo": "https://charts.example", "chart": "c"}) == ["c", "--repo", "https://charts.example"]
assert cm.chart_args({"repo": "docker.io/envoyproxy", "chart": "gateway-helm"}) == \
    ["oci://docker.io/envoyproxy/gateway-helm"], "no scheme: OCI registry"

single = {"kind": "Application", "metadata": {"name": "a"},
          "spec": {"source": {"repoURL": "r", "path": "p", "targetRevision": "main"}}}
assert list(cm.chart_sources(single)) == []

outside = {"kind": "Application", "metadata": {"name": "a"},
           "spec": {"source": {"repoURL": "r", "chart": "c", "targetRevision": "1",
                               "helm": {"valueFiles": ["/etc/values.yaml"]}}}}
try:
    list(cm.chart_sources(outside))
    raise AssertionError("value files outside the repo must be refused")
except ValueError:
    pass

assert cm.kubernetes_version().count(".") == 2 and cm.kubernetes_version().endswith(".0")

def plan(version, image):
    return {"kind": "Plan", "metadata": {"name": "p"},
            "spec": {"version": version, "upgrade": {"image": image}}}


V = "v1.37.4+k3s1"
assert cm.k3s_mismatches([plan(V, "rancher/k3s-upgrade:v1.37.4-k3s1" + DIGEST), pod], V) == []
assert cm.k3s_mismatches([plan("v1.37.5+k3s1", "rancher/k3s-upgrade:v1.37.4-k3s1" + DIGEST)], V) == \
    ["Plan p: version v1.37.5+k3s1"]
assert len(cm.k3s_mismatches([plan(V, "rancher/k3s-upgrade:v1.37.5-k3s1" + DIGEST)], V)) == 1
assert len(cm.k3s_mismatches([plan(V, "rancher/k3s-upgrade" + DIGEST)], V)) == 1, "no tag is a mismatch"
assert cm.k3s_mismatches([plan(V, "rancher/other:x")], V) == []

print("check_manifests: all tests passed")

# is_built: kustomizations with generators (KSOPS) are not built, their files stay checked
import tempfile  # noqa: E402

with tempfile.TemporaryDirectory() as d:
    k = pathlib.Path(d) / "kustomization.yaml"
    assert not cm.is_built(k), "missing kustomization"
    k.write_text("resources: [a.yaml]\n")
    assert cm.is_built(k)
    k.write_text("generators: [secret-generator.yaml]\n")
    assert not cm.is_built(k)
