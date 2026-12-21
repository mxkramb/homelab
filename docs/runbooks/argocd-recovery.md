# Runbook: Argo CD broken after an update

Argo CD manages itself (ADR 0012). If an update breaks it, it cannot apply the revert that would fix it. This runbook installs the last good version from Git by hand. It changes no data: applications keep running while Argo CD is down, only syncing stops.

## Symptoms

- `ansible/argocd-refresh.yml` or `ansible/verify.yml` fails at the Argo CD checks.
- Pods in namespace `argocd` crash or stay not ready:
  `tools/ansible-run ansible pi5 -b -m shell -a 'kubectl get pods -n argocd'`
- The last merged change touched `gitops/apps/argocd.yaml` or `gitops/platform/argocd/`.

## Steps

1. Find the change that broke it:

   ```bash
   git log --oneline -5 -- gitops/apps/argocd.yaml gitops/platform/argocd/
   ```

2. Revert it and push. Argo CD cannot pick it up yet, but Git is the source of truth again:

   ```bash
   git revert --no-edit <commit> && git push
   ```

3. Install that state by hand. `argocd_reinstall` renders the chart from the checkout and applies it over the broken version, then waits until every app is synced and healthy:

   ```bash
   tools/ansible-run ansible-playbook ansible/argocd.yml -e argocd_reinstall=true
   ```

4. Check:

   ```bash
   tools/ansible-run ansible-playbook ansible/verify.yml
   ```

5. Write down what broke (Renovate pull request, release notes) and, if needed, pin the version or exclude it in `renovate.json5` until a fixed release exists.

## If that is not enough

Last resort: delete Argo CD completely and bootstrap again. Its state (applications, settings) is in Git, so nothing is lost, with one trap: deleting an Application that carries the finalizer `resources-finalizer.argocd.argoproj.io` deletes everything it deployed, including workloads and volumes. None of the apps here sets it today; check first and remove it if it is there:

```bash
tools/ansible-run ansible pi5 -b -m shell -a "kubectl get applications -n argocd -o jsonpath='{range .items[*]}{.metadata.name} {.metadata.finalizers}{\"\\n\"}{end}'"
tools/ansible-run ansible pi5 -b -m shell -a "kubectl patch applications -n argocd --all --type merge -p '{\"metadata\":{\"finalizers\":null}}'"
```

Then `kubectl delete namespace argocd` and `ansible/argocd.yml` without the flag (a fresh bootstrap; it needs the age key from `.secrets/`). Workloads keep running meanwhile and are adopted again by the new Argo CD.

Tested 2026-12-21: step 3 against the running cluster (same version), all apps synced and healthy afterwards. A real failure has not been rehearsed yet.
