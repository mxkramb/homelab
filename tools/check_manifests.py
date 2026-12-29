"""Render and validate everything under gitops/, without cluster access or keys.

- Every Helm chart an Argo CD Application points to is rendered with its values.
- kubeconform checks the rendered charts and the plain manifests against the
  Kubernetes schemas of the cluster's version and the CRD catalog.
- Every kustomization without generators is built too (remote release manifests
  included), so its images and resources are checked like the rest.
- Every container image must be pinned by digest (ADR 0004).
- The k3s version agrees everywhere: Ansible's k3s_version, the upgrade Plans'
  version and their k3s-upgrade images (tag = version with "-" for "+").

SOPS files are left out: they cannot be decrypted here, and tools/check_sops.py
checks them. Runs in the tool container: tools/wz python3 -I tools/check_manifests.py
"""

import pathlib
import re
import subprocess
import sys
import tempfile

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
GITOPS = ROOT / "gitops"
# Schema sources, each pinned by commit (Renovate keeps them current): Kubernetes
# (standalone, and the referencing variant for kinds missing there, such as
# CustomResourceDefinition), then the CRD catalog
# renovate: datasource=git-refs depName=https://github.com/yannh/kubernetes-json-schema branch=master
K8S_SCHEMA_COMMIT = "d1c4696e4196b30341bd6831f1eaead0585ce936"
# renovate: datasource=git-refs depName=https://github.com/datreeio/CRDs-catalog branch=main
CRD_CATALOG_COMMIT = "6e41066928e40c53fca051e347546547ec96bb43"
_K8S = f"https://raw.githubusercontent.com/yannh/kubernetes-json-schema/{K8S_SCHEMA_COMMIT}"
SCHEMAS = [
    _K8S + "/{{.NormalizedKubernetesVersion}}-standalone{{.StrictSuffix}}/{{.ResourceKind}}{{.KindSuffix}}.json",
    _K8S + "/{{.NormalizedKubernetesVersion}}/{{.ResourceKind}}{{.KindSuffix}}.json",
    f"https://raw.githubusercontent.com/datreeio/CRDs-catalog/{CRD_CATALOG_COMMIT}"
    "/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json",
]
# Not Kubernetes resources: kustomize generator config
SKIP_KINDS = ["ksops"]


def ansible_k3s_version():
    return yaml.safe_load((ROOT / "ansible/inventory/group_vars/k3s_cluster.yml").read_text())["k3s_version"]


def kubernetes_version():
    """Schema version for the cluster's Kubernetes, from k3s_version (v1.37.4+k3s1 -> 1.37.0)."""
    k3s = ansible_k3s_version()
    major, minor = re.match(r"^v(\d+)\.(\d+)\.", k3s).groups()
    return f"{major}.{minor}.0"


class _Loader(yaml.SafeLoader):
    """SafeLoader that reads a bare "=" as a string, as YAML 1.2 and Kubernetes do
    (PyYAML gives it the YAML 1.1 "value" tag and fails; CRD enums contain it)."""


_Loader.yaml_implicit_resolvers = {
    k: [(tag, regexp) for tag, regexp in v if tag != "tag:yaml.org,2002:value"]
    for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def documents(text):
    return [d for d in yaml.load_all(text, Loader=_Loader) if isinstance(d, dict)]


def chart_sources(app):
    """Helm chart sources of an Application, with value files resolved against the repo."""
    spec = app.get("spec", {})
    sources = spec.get("sources") or [spec.get("source", {})]
    for source in sources:
        if "chart" not in source:
            continue
        values = []
        for f in source.get("helm", {}).get("valueFiles", []):
            # values from the private repo (domain names only) are not here; checked without them
            if f.startswith("$private/"):
                continue
            if not f.startswith("$values/"):
                raise ValueError(f"{app['metadata']['name']}: value file {f} is not from this repo")
            values.append(ROOT / f.removeprefix("$values/"))
        yield {
            "name": source.get("helm", {}).get("releaseName", app["metadata"]["name"]),
            "repo": source["repoURL"],
            "chart": source["chart"],
            "version": source["targetRevision"],
            "namespace": spec.get("destination", {}).get("namespace", "default"),
            "values": values,
        }


def images(node):
    """All values of 'image' keys in a manifest, recursively, and image volume references."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "image" and isinstance(value, str):
                yield value
            elif key == "image" and isinstance(value, dict) and isinstance(value.get("reference"), str):
                yield value["reference"]
            else:
                yield from images(value)
    elif isinstance(node, list):
        for item in node:
            yield from images(item)


def unpinned(docs):
    return sorted({i for d in docs for i in images(d) if not re.search(r"@sha256:[0-9a-f]{64}$", i)})


def k3s_mismatches(docs, expected):
    """Plans and k3s-upgrade images whose version is not the expected k3s version."""
    bad = []
    for doc in docs:
        if doc.get("kind") != "Plan":
            continue
        name = doc.get("metadata", {}).get("name", "?")
        version = doc.get("spec", {}).get("version")
        if version != expected:
            bad.append(f"Plan {name}: version {version}")
        for image in images(doc):
            if image.startswith("rancher/k3s-upgrade"):
                tag = re.match(r"^[^:@]+:([^@]+)", image)
                if not tag or tag.group(1).replace("-k3s", "+k3s") != expected:
                    bad.append(f"Plan {name}: image {image}")
    return bad


def is_built(path):
    """A kustomization without generators: those need the SOPS key and are not built."""
    return path.exists() and not yaml.safe_load(path.read_text()).get("generators")


def kustomize_builds(outdir):
    """Build every kustomization without generators (those need the SOPS key)."""
    for path in sorted(GITOPS.rglob("kustomization.yaml")):
        if not is_built(path):
            print(f"not built (needs the SOPS key): {path.parent.relative_to(ROOT)}", flush=True)
            continue
        out = subprocess.run(["kustomize", "build", str(path.parent)], check=True, capture_output=True, text=True).stdout
        target = pathlib.Path(outdir) / ("kustomize-" + "-".join(path.parent.relative_to(GITOPS).parts) + ".yaml")
        target.write_text(out)
        print(f"built {path.parent.relative_to(ROOT)}", flush=True)
        yield target


def plain_manifests():
    for path in sorted(GITOPS.rglob("*.yaml")):
        if path.name.endswith(".sops.yaml") or path.name == "kustomization.yaml" or path.name.startswith("values"):
            continue
        # Inside a kustomization the build output is checked instead; its inputs may be
        # plain config files (configMapGenerator)
        if any(is_built(d / "kustomization.yaml") for d in path.parents if d.is_relative_to(GITOPS)):
            continue
        yield path


def chart_args(source):
    """Chart reference for helm: a repoURL without scheme is an OCI registry (as in Argo CD)."""
    if "://" not in source["repo"]:
        return [f"oci://{source['repo']}/{source['chart']}"]
    return [source["chart"], "--repo", source["repo"]]


def render(source, outdir):
    cmd = ["helm", "template", source["name"], *chart_args(source),
           "--version", source["version"], "--namespace", source["namespace"], "--include-crds"]
    for v in source["values"]:
        cmd += ["--values", str(v)]
    out = subprocess.run(cmd, check=True, capture_output=True, text=True).stdout
    path = pathlib.Path(outdir) / f"{source['name']}-{source['chart']}.yaml"
    path.write_text(out)
    return path


def main():
    files = list(plain_manifests())
    rendered = []
    with tempfile.TemporaryDirectory() as tmp:
        for path in files:
            for doc in documents(path.read_text()):
                if doc.get("kind") == "Application":
                    for source in chart_sources(doc):
                        rendered.append(render(source, tmp))
                        print(f"rendered {source['chart']} {source['version']} for {doc['metadata']['name']}", flush=True)
        rendered += list(kustomize_builds(tmp))
        all_files = files + rendered
        all_docs = [d for f in all_files for d in documents(f.read_text())]
        bad = unpinned(all_docs)
        drift = sorted(set(k3s_mismatches(all_docs, ansible_k3s_version())))
        result = subprocess.run(
            ["kubeconform", "-strict", "-summary", "-kubernetes-version", kubernetes_version(),
             *[arg for url in SCHEMAS for arg in ("-schema-location", url)],
             "-skip", ",".join(SKIP_KINDS), *map(str, all_files)],
            check=False,
        )
    for image in bad:
        print(f"image not pinned by digest: {image}")
    for item in drift:
        print(f"k3s version differs from k3s_version {ansible_k3s_version()}: {item}")
    return 1 if bad or drift or result.returncode else 0


if __name__ == "__main__":
    sys.exit(main())
