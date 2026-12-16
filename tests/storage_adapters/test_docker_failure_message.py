"""A disposable server that cannot start says why, and never prints its password."""
from tests.storage_adapters.conftest import docker_failure


def test_the_end_of_docker_s_message_is_kept_and_the_password_is_removed():
    said = "Unable to find image 'x' locally\n" + "pull access denied " * 50 + "Aa7!secret was refused"

    found = docker_failure(said, "Aa7!secret")

    assert found.endswith("*** was refused") and "Aa7!secret" not in found and len(found) <= 400


def test_an_empty_message_is_named():
    assert docker_failure("", "Aa7!secret") == "docker printed nothing"
