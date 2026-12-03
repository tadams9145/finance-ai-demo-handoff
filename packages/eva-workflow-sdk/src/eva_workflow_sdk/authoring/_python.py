"""Lower the certified ACR Python subset without importing or evaluating author source."""

import ast
from collections.abc import Callable
from decimal import Decimal, InvalidOperation
from typing import Any, Never

from ._canonical import AuthoringError, canonical_json


def _fail(node: ast.AST, message: str, code: str = "unsupported_syntax") -> Never:
    raise AuthoringError(code, message, line=getattr(node, "lineno", None))


def _name(node: ast.AST | None, name: str) -> bool:
    return isinstance(node, ast.Name) and node.id == name


def _literal(node: ast.AST) -> str:
    if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
        raise AuthoringError(
            "unsupported_syntax",
            "A static string literal is required.",
            line=getattr(node, "lineno", None),
        )
    return node.value


def _without_docstring(body: list[ast.stmt]) -> list[ast.stmt]:
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        if isinstance(body[0].value.value, str):
            return body[1:]
    return body


def _step(step_id: str, op: str, binding: list[str], **edges: str) -> dict[str, Any]:
    return {"id": step_id, "op": op, "binding": binding, "next": edges}


class AcrPython:
    def __init__(self, source: str, profile: dict[str, Any], schema: dict[str, Any]):
        self.source = source
        self.profile = profile
        self.schema = schema
        self.symbols: dict[str, str] = {}
        self.handles: dict[str, str] = {}
        self.reserved = {"str", "list"}
        self.namespace = ""
        self.result_model = ""
        self.run = ""
        self.input = ""

    def lower(self) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        try:
            module = ast.parse(
                self.source, filename="<acr-author-source>", mode="exec", type_comments=True
            )
        except (SyntaxError, ValueError, RecursionError) as exc:
            raise AuthoringError(
                "unsupported_syntax",
                "Author source is outside the certified Python syntax.",
                line=getattr(exc, "lineno", None),
            ) from exc
        body = _without_docstring(module.body)
        if len(body) != 6 or module.type_ignores:
            _fail(
                module,
                "Expected two imports, two model declarations, one source namespace and one workflow.",
            )
        self._imports(body[:2])
        line = self._model(body[2], self.schema["line_author_fields"])
        self.result_model = self._model(body[3], self.schema["facts_author_fields"], line)
        self.namespace, call = self._assignment(body[4])
        args, _ = self._call(call, self.symbols["sources"], 1)
        if _literal(args[0]) != self.profile["namespace"]:
            _fail(call, "The source namespace is not certified.", "symbol_unresolved")
        self.reserved.add(self.namespace)
        if not isinstance(body[5], ast.FunctionDef):
            raise AuthoringError(
                "unsupported_syntax", "The workflow must be a synchronous function."
            )
        workflow = body[5]
        declaration = self._decorator(workflow)
        self._signature(workflow)
        steps = self._flow(_without_docstring(workflow.body))
        return declaration, steps

    def _imports(self, nodes: list[ast.stmt]) -> None:
        modules = self.profile["modules"]
        seen: set[str] = set()
        for node in nodes:
            if (
                not isinstance(node, ast.ImportFrom)
                or node.level
                or node.module is None
                or node.module not in modules
                or node.module in seen
            ):
                raise AuthoringError(
                    "unsupported_syntax",
                    "The author import is outside the profile.",
                    line=getattr(node, "lineno", None),
                )
            names = [alias.name for alias in node.names]
            if sorted(names) != sorted(modules[node.module]):
                _fail(node, "Use only the registered author import names.")
            seen.add(node.module)
            for alias in node.names:
                target = alias.asname or alias.name
                if target in self.reserved:
                    _fail(node, "An imported name cannot reuse another binding.")
                self.reserved.add(target)
                self.symbols[alias.name] = target

    def _model(self, node: ast.stmt, expected: dict[str, str], line: str | None = None) -> str:
        if (
            not isinstance(node, ast.ClassDef)
            or len(node.bases) != 1
            or not _name(node.bases[0], self.symbols["BaseModel"])
            or node.keywords
            or node.decorator_list
            or node.type_params
            or node.name in self.reserved
        ):
            raise AuthoringError(
                "schema_pin_mismatch",
                "Expected a closed structural BaseModel declaration.",
                line=getattr(node, "lineno", None),
            )
        fields: dict[str, str] = {}
        for field in _without_docstring(node.body):
            if (
                not isinstance(field, ast.AnnAssign)
                or not isinstance(field.target, ast.Name)
                or field.simple != 1
                or field.value is not None
                or field.target.id in fields
            ):
                raise AuthoringError(
                    "schema_pin_mismatch",
                    "Model fields must be distinct bare annotations.",
                    line=getattr(field, "lineno", None),
                )
            annotation = field.annotation
            if _name(annotation, "str"):
                kind = "str"
            elif (
                line
                and isinstance(annotation, ast.Subscript)
                and _name(annotation.value, "list")
                and _name(annotation.slice, line)
            ):
                kind = "list[Line]"
            else:
                raise AuthoringError(
                    "schema_pin_mismatch",
                    "Model field type is outside the profile.",
                    line=field.lineno,
                )
            fields[field.target.id] = kind
        if fields != expected:
            _fail(node, "Model fields differ from the pinned output schema.", "schema_pin_mismatch")
        self.reserved.add(node.name)
        return node.name

    def _assignment(self, node: ast.stmt) -> tuple[str, ast.expr]:
        if (
            not isinstance(node, ast.Assign)
            or len(node.targets) != 1
            or not isinstance(node.targets[0], ast.Name)
            or node.type_comment is not None
        ):
            raise AuthoringError(
                "unsupported_syntax",
                "Expected one simple assignment.",
                line=getattr(node, "lineno", None),
            )
        name = node.targets[0].id
        if name in self.reserved or name in self.handles:
            _fail(node, "A local binding cannot overwrite an existing binding.")
        return name, node.value

    def _alias(self, node: ast.AST, category: str, name: str) -> str:
        value = self.profile["symbols"][category].get(name)
        if value is None:
            _fail(
                node, f"No certified {category} symbol matches this reference.", "symbol_unresolved"
            )
        return str(value)

    def _product(self, node: ast.AST) -> str:
        if not isinstance(node, ast.Attribute) or not _name(node.value, self.namespace):
            raise AuthoringError(
                "symbol_unresolved",
                "The read must use a registered static product symbol.",
                line=getattr(node, "lineno", None),
            )
        return self._alias(node, "products", node.attr)

    def _decorator(self, workflow: ast.FunctionDef) -> dict[str, Any]:
        if len(workflow.decorator_list) != 1:
            _fail(workflow, "Expected one workflow decorator.")
        decorator = workflow.decorator_list[0]
        if (
            not isinstance(decorator, ast.Call)
            or not _name(decorator.func, self.symbols["workflow"])
            or decorator.args
        ):
            raise AuthoringError(
                "unsupported_syntax",
                "Expected literal workflow decorator options.",
                line=workflow.lineno,
            )
        options = {item.arg: item.value for item in decorator.keywords}
        if len(options) != len(decorator.keywords) or options.keys() != {
            "id",
            "owner",
            "data_class",
            "reads",
            "prompts",
            "rules",
            "approvers",
            "tests",
            "pass_mark",
        }:
            _fail(decorator, "The workflow decorator has missing, duplicate or unknown options.")
        metadata = {key: _literal(options[key]) for key in ("id", "owner", "data_class")}
        if (
            metadata["id"] != self.profile["workflow_id"]
            or metadata["owner"] != self.profile["owner"]
        ):
            _fail(
                decorator,
                "Workflow identity and owner must match the pinned profile.",
                "profile_mismatch",
            )
        reads = self._declared_set(options["reads"], "products")
        prompts = self._declared_set(options["prompts"], "prompts")
        pins = {
            key: self._alias(options[key], key, _literal(options[key]))
            for key in ("rules", "approvers", "tests")
        }
        if pins != self.profile["workflow_pins"]:
            _fail(
                decorator,
                "Declared rule, approver or test pin is inconsistent.",
                "profile_mismatch",
            )
        mark = options["pass_mark"]
        if not isinstance(mark, ast.Constant) or type(mark.value) not in (int, float):
            _fail(mark, "The pass mark must be a numeric token.")
        token = ast.get_source_segment(self.source, mark)
        try:
            value = Decimal((token or "").replace("_", ""))
            canonical_json(value)
        except (InvalidOperation, ValueError) as exc:
            raise AuthoringError(
                "invalid_declaration",
                "The pass mark is outside the exact decimal profile.",
                line=getattr(mark, "lineno", None),
            ) from exc
        if value != self.profile["pass_mark"]:
            _fail(
                mark,
                "The pass mark is inconsistent with the test suite profile.",
                "profile_mismatch",
            )
        return {**metadata, "reads": reads, "prompts": prompts, **pins, "pass_mark": value}

    def _declared_set(self, node: ast.AST, category: str) -> list[str]:
        if not isinstance(node, ast.List):
            raise AuthoringError(
                "unsupported_syntax",
                "Declared pin sets must be literal lists.",
                line=getattr(node, "lineno", None),
            )
        values = [
            self._product(element)
            if category == "products"
            else self._alias(element, category, _literal(element))
            for element in node.elts
        ]
        expected = set(self.profile["symbols"][category].values())
        if len(set(values)) != len(values) or set(values) != expected:
            _fail(
                node,
                f"The declared {category} set must exactly match the certified profile.",
                "invalid_declaration",
            )
        return sorted(values)

    def _signature(self, node: ast.FunctionDef) -> None:
        args = node.args
        if (
            node.name in self.reserved
            or node.returns is not None
            or node.type_comment is not None
            or node.type_params
            or len(args.args) != 2
            or args.posonlyargs
            or args.kwonlyargs
            or args.vararg
            or args.kwarg
            or args.defaults
        ):
            _fail(
                node,
                "Expected the harness argument and the certified input.",
                "invalid_input_schema",
            )
        run, input_arg = args.args
        if (
            run.arg in self.reserved
            or run.arg == input_arg.arg
            or run.annotation is not None
            or input_arg.arg in self.reserved
            or input_arg.arg != self.profile["input_name"]
            or not _name(input_arg.annotation, "str")
        ):
            _fail(node, "Expected an unannotated harness and acr_id: str.", "invalid_input_schema")
        self.run, self.input = run.arg, input_arg.arg
        self.reserved.update((node.name, self.run, self.input))

    def _call(
        self, node: ast.AST, method: str, count: int, *, harness: bool = False, output: bool = False
    ) -> tuple[list[ast.expr], list[ast.keyword]]:
        if not isinstance(node, ast.Call):
            raise AuthoringError(
                "unsupported_syntax",
                "A certified call is required.",
                line=getattr(node, "lineno", None),
            )
        func = node.func
        target = (
            isinstance(func, ast.Attribute) and _name(func.value, self.run) and func.attr == method
            if harness
            else _name(func, method)
        )
        if (
            not target
            or len(node.args) != count
            or any(isinstance(arg, ast.Starred) for arg in node.args)
            or [keyword.arg for keyword in node.keywords] != (["output"] if output else [])
        ):
            _fail(
                node,
                "The call target or argument shape is outside this certified step.",
                "invalid_shape_topology",
            )
        return node.args, node.keywords

    def _handle(self, node: ast.AST) -> str:
        if not isinstance(node, ast.Name) or node.id not in self.handles:
            raise AuthoringError(
                "unbound_parameter",
                "This argument requires a prior trusted handle.",
                line=getattr(node, "lineno", None),
            )
        return self.handles[node.id]

    def _bound_handles(self, args: list[ast.expr]) -> list[str]:
        return ["handle:" + self._handle(arg) for arg in args]

    def _read(self, node: ast.AST, *, first: bool) -> list[str]:
        args, _ = self._call(node, "read", 2, harness=True)
        product = self._product(args[0])
        slot = next(
            name for name, slot in self.profile["slots"].items() if slot["product"] == product
        )
        origin = self.profile["slots"][slot]["parameters"]
        received = (
            {"acr_id": {"from_input": self.input}}
            if first and _name(args[1], self.input)
            else {"agreement_id": {"from_receipt": self._handle(args[1]), "field": "agreement_id"}}
        )
        if received != origin:
            _fail(
                args[1],
                "Read parameter provenance differs from the registered slot.",
                "unbound_parameter",
            )
        return ["slot:" + slot, "parameters:" + slot]

    def _extract(self, node: ast.AST) -> list[str]:
        args, keywords = self._call(node, "extract", 2, harness=True, output=True)
        prompt = self._alias(args[0], "prompts", _literal(args[0]))
        if not _name(keywords[0].value, self.result_model):
            _fail(
                keywords[0], "Extraction must use the pinned LineFacts type.", "schema_pin_mismatch"
            )
        return [prompt, *self._bound_handles(args[1:]), self.profile["output_schema"]]

    def _rules(self, node: ast.AST) -> list[str]:
        args, _ = self._call(node, "decide", 4, harness=True)
        pin = self._alias(args[0], "rules", _literal(args[0]))
        if pin != self.profile["workflow_pins"]["rules"]:
            _fail(
                args[0], "No certified rule binding matches this invocation.", "undeclared_effect"
            )
        return ["rules", *self._bound_handles(args[1:])]

    def _draft(self, node: ast.AST) -> list[str]:
        args, _ = self._call(node, "draft", 2, harness=True)
        return [self._alias(args[0], "prompts", _literal(args[0])), *self._bound_handles(args[1:])]

    def _approve(self, node: ast.AST) -> list[str]:
        args, _ = self._call(node, "approve", 3, harness=True)
        return ["approvers", *self._bound_handles(args)]

    def _flow(self, body: list[ast.stmt]) -> list[dict[str, Any]]:
        if len(body) not in (7, 8, 9):
            raise AuthoringError(
                "invalid_shape_topology",
                "Expected six ordered operations and the two decision exits.",
            )
        prefix: list[tuple[str, str, Callable[[ast.AST], list[str]], dict[str, str]]] = [
            ("read_acr", "read", lambda node: self._read(node, first=True), {"ok": "read_open"}),
            (
                "read_open",
                "read",
                lambda node: self._read(node, first=False),
                {"ok": "extract_lines"},
            ),
            (
                "extract_lines",
                "extract",
                self._extract,
                {"ok": "apply_rules", "needs_review": "apply_rules"},
            ),
            ("apply_rules", "decide", self._rules, {"ok": "draft_summary"}),
            ("draft_summary", "draft", self._draft, {"ok": "review_request"}),
            (
                "review_request",
                "approve",
                self._approve,
                {"approve": "finish_approved", "return": "draft_return"},
            ),
        ]
        steps = []
        for statement, (step_id, op, resolve, edges) in zip(body[:6], prefix, strict=True):
            name, value = self._assignment(statement)
            steps.append(_step(step_id, op, resolve(value), **edges))
            self.handles[name] = step_id
        branch = body[6]
        if (
            not isinstance(branch, ast.If)
            or not isinstance(branch.test, ast.Attribute)
            or branch.test.attr != "approved"
            or not isinstance(branch.test.value, ast.Name)
            or self.handles.get(branch.test.value.id) != "review_request"
            or len(branch.body) != 1
            or (branch.orelse and len(body) != 7)
        ):
            raise AuthoringError(
                "branch_mismatch",
                "Only the verified review decision's approved predicate is allowed.",
                line=getattr(branch, "lineno", None),
            )
        approved = self._return_value(branch.body[0])
        returned = branch.orelse or body[7:]
        if len(returned) == 2:
            draft_name, draft_value = self._assignment(returned[0])
            reference = self._return_value(returned[1])
            if not _name(reference, draft_name):
                _fail(
                    reference,
                    "The return exit must finalize its protected draft.",
                    "branch_mismatch",
                )
        elif len(returned) == 1:
            draft_value = self._return_value(returned[0])
        else:
            _fail(branch, "Both decision exits must be present.", "branch_mismatch")
        steps.extend(
            [
                _step(
                    "finish_approved",
                    "finalize",
                    [
                        *self._bound_handles([approved]),
                        "decision:review_request",
                        "projection:saved-result@1",
                    ],
                    ok="approved_result",
                ),
                _step("draft_return", "draft", self._draft(draft_value), ok="finish_return"),
                _step(
                    "finish_return",
                    "finalize",
                    ["handle:draft_return", "decision:review_request"],
                    ok="returned",
                ),
            ]
        )
        return steps

    def _return_value(self, node: ast.stmt) -> ast.expr:
        if not isinstance(node, ast.Return) or node.value is None:
            raise AuthoringError(
                "branch_mismatch",
                "The decision branch must return its finalized handle.",
                line=getattr(node, "lineno", None),
            )
        args, _ = self._call(node.value, "finish", 1, harness=True)
        return args[0]
