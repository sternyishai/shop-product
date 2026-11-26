"""Check that an install on Kubernetes is healthy.

Exit code 0 = healthy, 1 = problems found. Scripts, Ansible and CI pipelines
can all read that exit code.
"""
import argparse
import sys
import time

from kubernetes import client, config

BAD_REASONS = {"ImagePullBackOff", "ErrImagePull", "CrashLoopBackOff",
               "CreateContainerConfigError"}


def check_nodes(core):
    problems = []
    for node in core.list_node().items:
        ready = next(c for c in node.status.conditions if c.type == "Ready")
        if ready.status != "True":
            problems.append(f"node {node.metadata.name} is not Ready")
    return problems


def check_deployments(apps, namespace):
    problems = []
    for d in apps.list_namespaced_deployment(namespace).items:
        name = d.metadata.name
        want = d.spec.replicas
        ready = d.status.ready_replicas or 0      # None means zero
        updated = d.status.updated_replicas or 0  # Pods on the NEW version
        total = d.status.replicas or 0            # old + new Pods
        seen = d.status.observed_generation or 0  # last change the controller saw

        if seen < d.metadata.generation or updated < want or total > updated:
            problems.append(f"deployment {name}: rollout not finished "
                            f"({updated}/{want} on the new version)")
        elif ready < want:
            problems.append(f"deployment {name}: {ready}/{want} ready")
    return problems


def check_pods(core, namespace):
    problems = []
    for pod in core.list_namespaced_pod(namespace).items:
        for c in pod.status.container_statuses or []:
            if c.state.waiting and c.state.waiting.reason in BAD_REASONS:
                problems.append(f"pod {pod.metadata.name}: {c.state.waiting.reason}")
    return problems


def run_checks(namespace):
    core = client.CoreV1Api()
    apps = client.AppsV1Api()
    return (check_nodes(core)
            + check_deployments(apps, namespace)
            + check_pods(core, namespace))


def main():
    parser = argparse.ArgumentParser(description="Check that an install is healthy.")
    parser.add_argument("-n", "--namespace", default="default")
    parser.add_argument("--wait", type=int, default=0, metavar="SECONDS",
                        help="keep retrying for up to this many seconds")
    args = parser.parse_args()

    config.load_kube_config()
    deadline = time.time() + args.wait

    while True:
        problems = run_checks(args.namespace)
        if not problems:
            print(f"OK: everything in '{args.namespace}' is healthy")
            return 0
        if time.time() >= deadline:
            break
        print(f"waiting... {len(problems)} problem(s) left")
        time.sleep(5)

    print("UNHEALTHY:")
    for p in problems:
        print(f"  - {p}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
