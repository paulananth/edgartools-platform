"""A disposable server that cannot start says why, and never prints its password."""
from tests.storage_adapters.conftest import docker_failure


def test_the_end_of_docker_s_message_is_kept_and_the_password_is_removed():
    said = "Unable to find image 'x' locally\n" + "pull access denied " * 50 + "Aa7!secret was refused"

    found = docker_failure(said, "Aa7!secret")

    assert found.endswith("*** was refused") and "Aa7!secret" not in found and len(found) <= 400


def test_an_empty_message_is_named():
    assert docker_failure("", "Aa7!secret") == "docker printed nothing"


from types import SimpleNamespace

from tests.storage_adapters.conftest import pull_from_any


def fake(refused):
    """A `docker pull` that refuses the registries named in `refused`, and the pulls it was asked for."""
    asked = []

    def run(command, **_):
        asked.append(command[-1])
        refusing = any(command[-1].startswith(prefix) for prefix in refused)
        return SimpleNamespace(returncode=1 if refusing else 0, stderr="429 Too Many Requests" if refusing else "")
    return run, asked


def test_the_next_registry_is_tried_when_one_refuses():
    run, asked = fake(refused=["mirror.gcr.io/"])

    found = pull_from_any("postgres:16", ("mirror.gcr.io/library/", "public.ecr.aws/docker/library/", ""), run, sleep=lambda s: None)

    assert found == "public.ecr.aws/docker/library/postgres:16" and asked[0].startswith("mirror.gcr.io/")


def test_every_registry_refusing_is_reported_with_the_last_message_after_each_was_tried_twice():
    run, asked = fake(refused=["mirror.gcr.io/", "public.ecr.aws/", "postgres"])

    try:
        pull_from_any("postgres:16", ("mirror.gcr.io/library/", "public.ecr.aws/docker/library/", ""), run, sleep=lambda s: None)
    except RuntimeError as error:
        assert "429 Too Many Requests" in str(error)
    else:
        raise AssertionError("a refused pull must be reported")
    assert len(asked) == 6
