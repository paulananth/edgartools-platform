"""The try page for one family.

A family is a file named ``bench_families/<name>.py``. It declares ``title``
and ``inputs``. Each input is ``{"name", "label"}``. When the family can be
tried, ``run(inputs, rule)`` returns one JSON object.

``<name>_full.py`` is loaded only when ``<name>.py`` is there too. It may
declare ``words``, a list of ``{"word", "stored"}``, and ``explain(rule)``
for Show the full rule. A short-word file with no family file is ignored.
"""

from __future__ import annotations

import html
import importlib.util
import json
from pathlib import Path

FAMILY_DIR = Path(__file__).resolve().parent / "bench_families"

BUTTONS = ("Try", "Show the full rule", "Keep a copy", "Store this draft")


class MissingFamily(Exception):
    """The named family file is not in the folder."""


def families(directory: Path | None = None) -> list[str]:
    """Family names, from the files in the folder. Short-word files are not families."""
    folder = _folder(directory)
    if not folder.is_dir():
        return []
    names = []
    for path in folder.glob("*.py"):
        stem = path.stem
        if stem.startswith("_") or stem.endswith("_full"):
            continue
        names.append(stem)
    return sorted(names)


def matches(actual, expected) -> bool:
    """JSON equality. Key order is ignored. List order counts."""
    return _json(actual) == _json(expected)


def build_case(family: str, rule: str, inputs: dict, expected, actual) -> dict:
    return {
        "family": family,
        "rule": rule,
        "inputs": inputs,
        "expected": expected,
        "actual": actual,
        "passed": matches(actual, expected),
    }


def load_full(name: str, directory: Path | None = None):
    """The short-word module, or None when the family file is absent."""
    folder = _folder(directory)
    _check_name(name)
    if not _family_path(name, folder).is_file():
        return None
    path = folder / f"{name}_full.py"
    if not path.is_file():
        return None
    return _load(path)


def attempt(name: str, rule: str, inputs: dict, directory: Path | None = None) -> dict:
    """Try the pasted rule. A family with no ``run`` refuses."""
    family = load_family(name, directory)
    run = getattr(family, "run", None)
    if not callable(run):
        return {"refused": "This family cannot be tried yet."}
    result = run(inputs, rule)
    if not isinstance(result, dict):
        return {"refused": "The result is not one JSON object."}
    return result


def show_full(name: str, rule: str, directory: Path | None = None) -> dict:
    """The stored key beside each typed word, or a refusal."""
    folder = _folder(directory)
    _check_name(name)
    if not _family_path(name, folder).is_file():
        raise MissingFamily(f"No family named {name}.")
    full = load_full(name, directory)
    if full is None:
        return {"refused": "This family has no short words yet."}
    explain = getattr(full, "explain", None)
    if callable(explain):
        result = explain(rule)
        if not isinstance(result, dict):
            return {"refused": "The result is not one JSON object."}
        return result
    words = getattr(full, "words", None)
    if not isinstance(words, list):
        return {"refused": "This family has no short words yet."}
    return {"lines": list(words)}


def present(name: str, directory: Path | None = None, *, action_token: str | None = None) -> str:
    """Render one family's page; a token enables actions from the local server."""
    family = load_family(name, directory)
    title = getattr(family, "title", None)
    declared = getattr(family, "inputs", None)
    if not isinstance(title, str) or not _inputs_ok(declared):
        raise MissingFamily(f"The family {name} does not declare a title and inputs.")
    full = load_full(name, directory)
    words = []
    if full is not None and isinstance(getattr(full, "words", None), list):
        words = list(full.words)
    return _page(name, title, declared, words, action_token)


def press(button: str, name: str, *, rule: str = "", inputs: dict | None = None,
          expected=None, path: Path | None = None, directory: Path | None = None) -> dict:
    """Press one of the four buttons. The result is one JSON object."""
    if button not in BUTTONS:
        return {"refused": "That button is not on the page."}
    pasted = dict(inputs or {})
    if button == "Try":
        return _tried(name, rule, pasted, expected, directory)
    if button == "Show the full rule":
        return show_full(name, rule, directory)
    case = _case_for_save(name, rule, pasted, expected, directory)
    if button == "Keep a copy":
        from .bench_keep import keep_copy
        return keep_copy(case, path)
    from .bench_store import store_draft
    return store_draft(case)


def load_family(name: str, directory: Path | None = None):
    folder = _folder(directory)
    _check_name(name)
    path = _family_path(name, folder)
    if not path.is_file():
        raise MissingFamily(f"No family named {name}.")
    return _load(path)


def _tried(name: str, rule: str, inputs: dict, expected, directory: Path | None) -> dict:
    actual = attempt(name, rule, inputs, directory)
    if set(actual) == {"refused"}:
        return actual
    return build_case(name, rule, inputs, expected, actual)


def _case_for_save(name: str, rule: str, inputs: dict, expected, directory: Path | None) -> dict:
    actual = attempt(name, rule, inputs, directory)
    if set(actual) == {"refused"}:
        actual = None
    return build_case(name, rule, inputs, expected, actual)


def _page(family: str, title: str, declared: list[dict], words: list,
          action_token: str | None) -> str:
    fields = []
    for item in declared:
        ident = html.escape(item["name"], quote=True)
        label = html.escape(item["label"], quote=True)
        fields.append(
            f'<div class="field"><label for="input-{ident}">{label}</label>'
            f'<textarea id="input-{ident}" name="{ident}" data-input '
            f'spellcheck="false"></textarea></div>'
        )
    shown = []
    for item in words:
        if isinstance(item, dict) and isinstance(item.get("word"), str) and isinstance(item.get("stored"), str):
            shown.append(
                f'<li><span>{html.escape(item["word"])}</span>'
                f'<code>{html.escape(item["stored"])}</code></li>'
            )
    word_list = (
        '<section class="word-list" aria-labelledby="word-list-title">'
        '<h2 id="word-list-title">Words and stored keys</h2>'
        f'<ul>{"".join(shown)}</ul></section>'
        if shown else ""
    )
    buttons = "".join(
        f'<button type="button" data-action="{html.escape(name, quote=True)}"'
        f' class="{"primary" if name == "Try" else "secondary"}">'
        f'{html.escape(name)}</button>'
        for name in BUTTONS
    )
    safe_title = html.escape(title, quote=True)
    safe_family = html.escape(family, quote=True)
    safe_token = html.escape(action_token or "", quote=True)
    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        '<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
        f'<title>{safe_title} · Rules Try</title>\n'
        '<style>\n'
        ':root{color-scheme:light dark;--page:#f4f6f8;--surface:#fff;--ink:#182230;'
        '--muted:#536273;--line:#d7dee7;--accent:#155eef;--accent-ink:#fff;'
        '--good:#067647;--bad:#b42318;--focus:#84adff}'
        '@media(prefers-color-scheme:dark){:root{--page:#121820;--surface:#1b2530;'
        '--ink:#f0f4f8;--muted:#b7c2cf;--line:#344353;--accent:#84adff;'
        '--accent-ink:#101828;--good:#75e0a7;--bad:#fda29b;--focus:#84adff}}'
        '*{box-sizing:border-box}body{margin:0;background:var(--page);color:var(--ink);'
        'font:16px/1.5 system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}'
        '.skip{position:absolute;left:-10000px;top:8px}.skip:focus{left:8px;z-index:2;'
        'padding:8px 12px;background:var(--surface);color:var(--ink)}'
        'main{max-width:1120px;margin:0 auto;padding:32px 24px 48px}'
        '.masthead{display:flex;justify-content:space-between;align-items:center;gap:16px;'
        'border-bottom:1px solid var(--line);padding-bottom:18px}'
        '.eyebrow{margin:0;color:var(--muted);font-size:12px;font-weight:700;letter-spacing:.08em}'
        'h1{margin:24px 0 4px;font-size:clamp(24px,4vw,32px);line-height:1.2;text-wrap:balance}'
        '.subtitle{margin:0 0 24px;color:var(--muted)}'
        '.family{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px;color:var(--muted)}'
        '.state{display:flex;align-items:center;gap:9px;min-height:40px;padding:8px 12px;'
        'border:1px solid var(--line);border-radius:8px;background:var(--surface);font-size:13px}'
        '.state[data-kind=success]{border-color:var(--good)}.state[data-kind=error]{border-color:var(--bad)}'
        '.state[data-kind=busy]{border-color:var(--accent)}'
        '.spinner{width:14px;height:14px;border:2px solid var(--line);border-top-color:var(--accent);'
        'border-radius:50%;animation:spin .8s linear infinite}.spinner[hidden]{display:none}'
        '@keyframes spin{to{transform:rotate(360deg)}}'
        '.layout{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:20px}'
        '.panel{min-width:0;padding:20px;border:1px solid var(--line);border-radius:12px;background:var(--surface)}'
        '.panel h2,.word-list h2{margin:0 0 14px;font-size:16px}'
        '.field{margin-bottom:16px}.field:last-child{margin-bottom:0}'
        'label{display:block;margin-bottom:6px;font-size:13px;font-weight:650}'
        'textarea,input{width:100%;min-height:44px;padding:10px 12px;border:1px solid var(--line);'
        'border-radius:7px;background:var(--surface);color:var(--ink);font:13px/1.5 ui-monospace,'
        'SFMono-Regular,Menlo,monospace}textarea{min-height:84px;resize:vertical}'
        'textarea:focus-visible,input:focus-visible,button:focus-visible{outline:3px solid var(--focus);'
        'outline-offset:2px}textarea[aria-invalid=true]{border-color:var(--bad)}'
        '.help{margin:6px 0 0;color:var(--muted);font-size:12px}'
        '.output-grid{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:20px}'
        '.output{min-width:0;padding:16px;border:1px solid var(--line);border-radius:10px;background:var(--surface)}'
        '.output h2{margin:0 0 8px;font-size:14px}.output pre{max-height:230px;overflow:auto;'
        'margin:0;white-space:pre-wrap;overflow-wrap:anywhere;font:12px/1.5 ui-monospace,'
        'SFMono-Regular,Menlo,monospace}.output[hidden]{display:none}'
        '.actions{display:flex;flex-wrap:wrap;align-items:center;gap:10px;margin-top:18px}'
        'button{min-height:44px;padding:9px 14px;border:1px solid var(--line);border-radius:7px;'
        'font:600 13px/1.2 system-ui,-apple-system,sans-serif;cursor:pointer}'
        'button.primary{background:var(--accent);border-color:var(--accent);color:var(--accent-ink)}'
        'button.secondary{background:var(--surface);color:var(--ink)}'
        'button:hover:not(:disabled){filter:brightness(.96)}button:disabled{cursor:wait;opacity:.65}'
        '.save-path{flex:1 1 260px;max-width:520px}.save-path input{min-height:44px}'
        '.word-list{margin-top:20px;padding:16px 20px;border:1px solid var(--line);'
        'border-radius:10px;background:var(--surface)}.word-list ul{display:grid;'
        'grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:8px 20px;list-style:none;'
        'margin:0;padding:0}.word-list li{display:flex;justify-content:space-between;gap:12px}'
        '.word-list code{color:var(--muted)}.draft-note{flex-basis:100%;margin:0;color:var(--muted);font-size:12px}'
        'noscript{display:block;margin-top:14px;color:var(--bad)}'
        '@media(max-width:720px){main{padding:20px 16px 32px}.layout,.output-grid{grid-template-columns:1fr}'
        '.masthead{align-items:flex-start;flex-direction:column}.state{width:100%}}'
        '@media(prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important;'
        'animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important}}'
        '</style></head>\n'
        '<body><a class="skip" href="#main">Skip to content</a>\n'
        f'<main id="main"><header class="masthead"><p class="eyebrow">EDGARTOOLS / RULES TRY</p>'
        f'<span class="family">Family: {safe_family}</span></header>\n'
        f'<h1>{safe_title}</h1><p class="subtitle">Try one rule on supplied input. A draft is not activated.</p>\n'
        '<div id="try-status" class="state" role="status" aria-live="polite" aria-atomic="true" data-kind="ready">'
        '<span id="try-spinner" class="spinner" aria-hidden="true" hidden></span>'
        '<span id="try-status-text">Ready. Try the rule to compare expected and actual output.</span></div>\n'
        f'<form id="try-form" data-action-token="{safe_token}" novalidate>\n'
        '<div class="layout"><section class="panel" aria-labelledby="inputs-title">'
        f'<h2 id="inputs-title">Inputs</h2>{"".join(fields)}</section>\n'
        '<section class="panel" aria-labelledby="rule-title"><h2 id="rule-title">Rule</h2>'
        '<div class="field"><label for="rule">Rule as JSON</label>'
        '<textarea id="rule" name="rule" spellcheck="false" aria-describedby="rule-help"></textarea>'
        '<p id="rule-help" class="help">Use the words for this family. “Show the full rule” reveals their stored keys.</p>'
        '</div></section></div>\n'
        '<section class="panel" style="margin-top:20px" aria-labelledby="expected-title">'
        '<h2 id="expected-title">Expected output</h2><label class="field" for="expected">Expected output, as JSON</label>'
        '<textarea id="expected" name="expected" spellcheck="false" aria-describedby="expected-help"></textarea>'
        '<p id="expected-help" class="help">Leave empty to inspect the actual output without comparing it.</p></section>\n'
        '<div class="actions"><button type="button" data-action="Try" class="primary">Try</button>'
        '<button type="button" data-action="Show the full rule" class="secondary">Show the full rule</button>'
        '<button type="button" data-action="Keep a copy" class="secondary">Keep a copy</button>'
        '<button type="button" data-action="Store this draft" class="secondary">Store this draft</button>'
        '<div class="save-path"><label for="copy-path">Copy path</label>'
        '<input id="copy-path" name="path" type="text" autocomplete="off" placeholder="Choose a path when keeping a copy"></div>'
        '<p class="draft-note">Store this draft saves a draft only; it does not activate a rule.</p></div>\n'
        '<section id="try-output" class="output-grid" aria-label="Try result" hidden>'
        '<article id="expected-panel" class="output" hidden><h2>Expected</h2><pre id="expected-result"></pre></article>'
        '<article id="actual-panel" class="output" hidden><h2>Actual</h2><pre id="actual-result"></pre></article>'
        '<article id="details-panel" class="output" hidden><h2>Action details</h2><pre id="action-details"></pre></article>'
        '</section></form>\n'
        f'{word_list}<noscript>Enable JavaScript to use the Rules Try actions.</noscript>\n'
        '<script>\n'
        '(() => {\n'
        '  const form = document.getElementById("try-form");\n'
        '  const status = document.getElementById("try-status");\n'
        '  const statusText = document.getElementById("try-status-text");\n'
        '  const spinner = document.getElementById("try-spinner");\n'
        '  const output = document.getElementById("try-output");\n'
        '  const actionButtons = [...form.querySelectorAll("[data-action]")];\n'
        '  const expectedInput = document.getElementById("expected");\n'
        '  const inputFields = [...form.querySelectorAll("textarea[data-input]")];\n'
        '  const ruleInput = document.getElementById("rule");\n'
        '  const savePath = document.getElementById("copy-path");\n'
        '  const token = form.dataset.actionToken;\n'
        '  const setStatus = (message, kind) => { statusText.textContent = message; status.dataset.kind = kind; };\n'
        '  const showJson = (element, value) => { element.textContent = JSON.stringify(value, null, 2); };\n'
        '  if (!token) {\n'
        '    setStatus("Open this page with --serve to enable actions.", "ready");\n'
        '    actionButtons.forEach(button => { button.disabled = true; });\n'
        '    return;\n'
        '  }\n'
        '  async function runAction(button) {\n'
        '    let expected;\n'
        '    const hasExpected = expectedInput.value.trim() !== "";\n'
        '    expectedInput.removeAttribute("aria-invalid");\n'
        '    if (button === "Try" && hasExpected) {\n'
        '      try { expected = JSON.parse(expectedInput.value); }\n'
        '      catch (_) { expectedInput.setAttribute("aria-invalid", "true"); setStatus("Expected output must be valid JSON.", "error"); expectedInput.focus(); return; }\n'
        '    }\n'
        '    const inputs = Object.fromEntries(inputFields.map(field => [field.name, field.value]));\n'
        '    const messages = {"Try":"Trying the rule…","Show the full rule":"Showing the full rule…",'
        '      "Keep a copy":"Preparing the copy…","Store this draft":"Storing the draft…"};\n'
        '    actionButtons.forEach(item => { item.disabled = true; });\n'
        '    form.setAttribute("aria-busy", "true"); spinner.hidden = false; setStatus(messages[button], "busy");\n'
        '    output.hidden = true;\n'
        '    try {\n'
        '      const response = await fetch("/action", {method:"POST",headers:{"Content-Type":"application/json",'
        '        "X-Rules-Try-Token":token},body:JSON.stringify({button,rule:ruleInput.value,inputs,'
        '        expected:hasExpected ? expected : null,path:savePath.value || null})});\n'
        '      const result = await response.json();\n'
        '      output.hidden = false;\n'
        '      if (Object.hasOwn(result, "passed")) {\n'
        '        document.getElementById("expected-panel").hidden = false;\n'
        '        document.getElementById("actual-panel").hidden = false;\n'
        '        if (hasExpected) showJson(document.getElementById("expected-result"), result.expected);\n'
        '        else document.getElementById("expected-result").textContent = "No expected output supplied.";\n'
        '        showJson(document.getElementById("actual-result"), result.actual);\n'
        '        document.getElementById("details-panel").hidden = true;\n'
        '        if (!hasExpected) setStatus("Try complete. Inspect actual output; no expected output was supplied.", "ready");\n'
        '        else if (result.passed) setStatus("Passed. Actual output matches expected.", "success");\n'
        '        else setStatus("Does not match. Compare expected and actual output.", "error");\n'
        '      } else {\n'
        '        document.getElementById("expected-panel").hidden = true;\n'
        '        document.getElementById("actual-panel").hidden = true;\n'
        '        document.getElementById("details-panel").hidden = false;\n'
        '        showJson(document.getElementById("action-details"), result);\n'
        '        if (result.refused) setStatus("Refused. " + result.refused, "error");\n'
        '        else if (button === "Show the full rule" && result.document && typeof result.document === "object" && !Array.isArray(result.document)) {\n'
        '          ruleInput.value = JSON.stringify(result.document, null, 2);\n'
        '          setStatus("Full rule populated. Press Try to run it.", "success");\n'
        '        }\n'
        '        else if (button === "Show the full rule") setStatus("Full rule shown.", "success");\n'
        '        else if (result.kept) setStatus("Copy saved to " + result.kept, "success");\n'
        '        else if (result.stored) setStatus("Draft stored as " + result.stored + ". It is not active.", "success");\n'
        '        else if (!response.ok) setStatus("Action failed. Keep your inputs and retry.", "error");\n'
        '        else setStatus("Action complete.", "success");\n'
        '      }\n'
        '    } catch (_) {\n'
        '      output.hidden = false; document.getElementById("details-panel").hidden = false;\n'
        '      document.getElementById("expected-panel").hidden = true; document.getElementById("actual-panel").hidden = true;\n'
        '      document.getElementById("action-details").textContent = "The local Rules Try server did not return a result.";\n'
        '      setStatus("Connection failed. Your inputs are kept; retry the action.", "error");\n'
        '    } finally {\n'
        '      form.removeAttribute("aria-busy"); spinner.hidden = true;\n'
        '      actionButtons.forEach(item => { item.disabled = false; });\n'
        '    }\n'
        '  }\n'
        '  actionButtons.forEach(button => button.addEventListener("click", () => runAction(button.dataset.action)));\n'
        '})();\n'
        '</script></main></body></html>\n'
    )


def _inputs_ok(declared) -> bool:
    if not isinstance(declared, list):
        return False
    for item in declared:
        if not isinstance(item, dict):
            return False
        name = item.get("name")
        label = item.get("label")
        if not isinstance(name, str) or not isinstance(label, str) or not name or not label:
            return False
        if Path(name).name != name:
            return False
    return True


def _folder(directory: Path | None) -> Path:
    return FAMILY_DIR if directory is None else Path(directory)


def _family_path(name: str, folder: Path) -> Path:
    return folder / f"{name}.py"


def _check_name(name: str) -> None:
    if (not isinstance(name, str) or not name or name.startswith("_") or name.endswith("_full")
            or Path(name).name != name or "/" in name or "\\" in name):
        raise MissingFamily(f"No family named {name}.")


def _load(path: Path):
    spec = importlib.util.spec_from_file_location(f"rules_try_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise MissingFamily(f"No family named {path.stem.removesuffix('_full')}.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _json(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)
