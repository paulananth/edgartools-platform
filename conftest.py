"""Tests read the checkout's assembled install, built on loading this file: pytest loads it before any test folder's
conftest, so before anything imports the rules."""

import os


def _assemble():
    if os.environ.get("PYTEST_XDIST_WORKER"):  # a test worker: the controller assembled before starting it
        return
    try:
        from edgar_warehouse import ark
        from edgar_warehouse.rules import files
    except ImportError:  # a run with no project environment (skills, tickets and docs) reads no rules
        return
    ark.assemble(files.CHECKOUT, files.INSTALL)


_assemble()
