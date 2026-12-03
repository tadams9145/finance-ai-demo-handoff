"""Generate a local, searchable reference from the actual runtime OpenAPI schema."""

import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from studio_lab.api import create_app  # noqa: E402
from studio_lab.runtime import Studio  # noqa: E402

HTML = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Workflow Studio offline API reference</title><link rel="stylesheet" href="reference.css">
<main><p>Workflow Studio · synthetic and offline</p><h1>API reference</h1>
<p>Generated from the packaged runtime. Dynamic workflow payloads still require the
immutable release contract and runtime validation. This reference grants no permissions.</p>
<p><a href="../index.html#/api">Open Studio</a> · <a href="openapi.json">OpenAPI JSON</a>
· <a href="audit.json">Schema audit</a></p>
<label for="search">Find endpoints or schemas</label>
<input id="search" type="search" placeholder="Search method, path, field or schema">
<p id="count" role="status"></p><div id="results"></div></main>
<script src="reference.js"></script></html>
"""

CSS = """*{box-sizing:border-box}body{margin:0;color:#18242c;background:#f7f8fa;
font:16px/1.55 system-ui,sans-serif}main{max-width:1080px;margin:auto;padding:32px 24px}
h1{font-size:32px}a{color:#164f91}label{display:block;font-weight:600}input{font:inherit;
width:100%;padding:12px;border:1px solid #788591;border-radius:6px}input:focus-visible,
summary:focus-visible,a:focus-visible{outline:3px solid #276ace;outline-offset:3px}
details{margin:16px 0;padding:16px;border:1px solid #c6ccd4;border-radius:8px;background:white}
summary{cursor:pointer;font-weight:600;overflow-wrap:anywhere}pre{white-space:pre-wrap;
overflow-wrap:anywhere;font-size:13px}p{max-width:85ch}@media(max-width:480px){main{padding:20px 14px}}
"""


def documents() -> dict[str, str]:
    with TemporaryDirectory(prefix="eva-openapi-") as directory:
        studio = Studio(Path(directory) / "schema.sqlite")
        try:
            schema = create_app(studio).openapi()
        finally:
            studio.close()
    audit = schema.get("x-eva-schema-audit", {"schema_version": 1, "status": "not_audited"})
    records = []
    for path, methods in sorted(schema["paths"].items()):
        for method, operation in sorted(methods.items()):
            if method in {"get", "post", "put", "patch", "delete", "head", "options"}:
                records.append({"title": f"{method.upper()} {path}", "body": operation})
    for name, definition in sorted(schema.get("components", {}).get("schemas", {}).items()):
        records.append({"title": f"Schema · {name}", "body": definition})
    records.append({"title": "Schema completeness audit", "body": audit})
    # Bundled data makes the standalone reference work through file:// without fetch/CORS.
    script = "const records = " + json.dumps(records, ensure_ascii=True, sort_keys=True) + ";\n"
    script += """const search=document.querySelector('#search');
const results=document.querySelector('#results');const count=document.querySelector('#count');
function render(){const query=search.value.toLowerCase().trim();
const selected=records.filter(row=>JSON.stringify(row).toLowerCase().includes(query));
results.replaceChildren();for(const row of selected){const item=document.createElement('details');
const title=document.createElement('summary');title.textContent=row.title;
const body=document.createElement('pre');body.textContent=JSON.stringify(row.body,null,2);
item.append(title,body);results.append(item)}count.textContent=selected.length+' matching entries';}
search.addEventListener('input',render);render();
"""
    return {
        "index.html": HTML,
        "reference.css": CSS,
        "reference.js": script,
        "openapi.json": json.dumps(schema, indent=2, sort_keys=True) + "\n",
        "audit.json": json.dumps(audit, indent=2, sort_keys=True) + "\n",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--check", action="store_true", help="Read-only schema/document drift check"
    )
    args = parser.parse_args()
    generated = documents()
    if args.check:
        drift = [
            name
            for name, text in generated.items()
            if not (args.output / name).is_file() or (args.output / name).read_text() != text
        ]
        print(json.dumps({"schema_version": 1, "drift": drift, "files": len(generated)}))
        raise SystemExit(bool(drift))
    if args.output.exists() and (args.output.is_symlink() or any(args.output.iterdir())):
        parser.error("Choose a new or empty directory; existing documentation is preserved.")
    args.output.mkdir(parents=True, exist_ok=True)
    for name, text in generated.items():
        (args.output / name).write_text(text, encoding="utf-8")
    print(json.dumps({"files": sorted(generated), "output": str(args.output)}))


if __name__ == "__main__":
    main()
