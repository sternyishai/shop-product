"""Unit tests for healthcheck.py. No cluster needed: we pass in fake objects."""
from types import SimpleNamespace as Fake

import healthcheck


def deployment(want=3, ready=3, updated=3, total=3, generation=2, observed=2):
    """A fake Deployment with only the fields healthcheck.py reads."""
    return Fake(
        metadata=Fake(name="shop-web", generation=generation),
        spec=Fake(replicas=want),
        status=Fake(ready_replicas=ready, updated_replicas=updated,
                    replicas=total, observed_generation=observed),
    )


class FakeApps:
    """Stands in for client.AppsV1Api(): returns the Deployments we give it."""

    def __init__(self, *deployments):
        self.deployments = list(deployments)

    def list_namespaced_deployment(self, namespace):
        return Fake(items=self.deployments)


def test_healthy_deployment_has_no_problems():
    assert healthcheck.check_deployments(FakeApps(deployment()), "default") == []


def test_ready_but_rollout_not_finished_is_a_problem():
    # Lesson 6's bug: the old Pods keep 3/3 ready while the new version is broken.
    stuck = deployment(ready=3, updated=1, total=4)
    problems = healthcheck.check_deployments(FakeApps(stuck), "default")
    assert len(problems) == 1
    assert "rollout not finished" in problems[0]


def test_brand_new_deployment_with_empty_status_does_not_crash():
    new = deployment(ready=None, updated=None, total=None, observed=None)
    assert len(healthcheck.check_deployments(FakeApps(new), "default")) == 1


def test_pod_stuck_on_image_pull_is_reported():
    pod = Fake(metadata=Fake(name="shop-web-abc"),
               status=Fake(container_statuses=[
                   Fake(state=Fake(waiting=Fake(reason="ImagePullBackOff")))]))

    class FakeCore:
        def list_namespaced_pod(self, namespace):
            return Fake(items=[pod])

    problems = healthcheck.check_pods(FakeCore(), "default")
    assert problems == ["pod shop-web-abc: ImagePullBackOff"]
