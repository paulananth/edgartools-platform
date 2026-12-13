"""Tests read the checkout's assembled install, built once before any test imports the rules."""


def pytest_configure(config):
    if hasattr(config, "workerinput"):  # a test worker: the controller assembled before starting it
        return
    try:
        from edgar_warehouse import ark
        from edgar_warehouse.rules import files
    except ImportError:  # a run with no project environment (skills, tickets and docs) reads no rules
        return
    ark.assemble(files.CHECKOUT, files.INSTALL)
