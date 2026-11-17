"""Explainable finite partition proof for the supported unique-table subset."""

from dataclasses import dataclass
from decimal import Decimal
from itertools import product
from math import prod

from .logic_engine_numeric import MAX_INTEGER, Failure

ANALYZER = "unique/1"
MAX_WITNESSES = 20_000
MAX_PROOF_CHECKS = 200_000
ABSENT = object()
PRESENT = object()


class Unproved(Exception):
    pass


@dataclass(frozen=True)
class Term:
    kind: str
    name: str | None
    value: object = None
    sign: int = 1

    def evaluate(self, env: dict):
        if self.name is None:
            return self.value
        value = env[self.name]
        if self.kind == "integer" and value is not None and value is not ABSENT:
            return self.sign * value + self.value
        return value


class Proof:
    def __init__(self, program) -> None:
        self.definition = program.definition
        self.inputs = {field.name: field for field in program.inputs}
        self.terms = {
            name: Term(field.format or field.type, name, 0) for name, field in self.inputs.items()
        }
        self.constants: dict[str, set] = {}
        self.total = True
        for entry in self.definition["derived"]:
            try:
                self.terms[entry["name"]] = self.term(entry["expr"], derived=True)
            except Unproved:
                self.total = False

    def interval(self, name: str) -> tuple[int, int]:
        field = self.inputs[name]
        minimum = self.definition["constraints"].get(name, {}).get("minimum", -MAX_INTEGER)
        if field.enum:
            values = [value for value in field.enum if value >= minimum]
            if not values:
                raise Unproved
            return min(values), max(values)
        return minimum, MAX_INTEGER

    def term(self, expr: dict, *, derived: bool = False) -> Term:
        op = expr["op"]
        if op == "ref":
            term = self.terms.get(expr["name"])
            if term is None:
                raise Unproved
            return term
        if op == "literal":
            kind = expr["type"]
            value = Decimal(expr["value"]) if kind == "decimal" else expr["value"]
            return Term(kind, None, value)
        if op not in {"add", "sub"}:
            raise Unproved
        left, right = (self.term(arg, derived=derived) for arg in expr["args"])
        if left.kind != "integer" or right.kind != "integer":
            raise Unproved
        if left.name is not None and right.name is not None:
            raise Unproved
        sign = 1 if op == "add" else -1
        offset = left.value + sign * right.value
        name = left.name if left.name is not None else right.name
        if name is None:
            if abs(offset) > MAX_INTEGER:
                raise Unproved
            return Term("integer", None, offset)
        relative_sign = left.sign if left.name is not None else sign * right.sign
        if (self.inputs[name].nullable or not self.inputs[name].required) and derived:
            raise Unproved
        bounds = (relative_sign * value + offset for value in self.interval(name))
        if any(abs(bound) > MAX_INTEGER for bound in bounds):
            raise Unproved
        return Term("integer", name, offset, relative_sign)

    def observe(self, term: Term, value=ABSENT, *, ordered=False) -> None:
        name = term.name
        if name is None:
            return
        values = self.constants.setdefault(name, set())
        if value is ABSENT:
            return
        field = self.inputs[name]
        if field.enum or field.type == "boolean":
            return
        if term.kind == "integer":
            values.add(term.sign * (value - term.value))
        elif term.kind == "string" and not ordered:
            values.add(value)
        else:
            raise Unproved

    def comparison(self, op: str, left: Term, right: Term):
        ordered = op in {"lt", "le", "gt", "ge"}
        if left.name is not None and right.name is not None:
            if all(
                self.inputs[name].enum or self.inputs[name].type == "boolean"
                for name in (left.name, right.name)
            ):
                self.observe(left)
                self.observe(right)
            else:
                raise Unproved
        elif left.name is not None:
            self.observe(left, right.value, ordered=ordered)
        elif right.name is not None:
            self.observe(right, left.value, ordered=ordered)
        return lambda env: _compare(op, left.evaluate(env), right.evaluate(env))

    def predicate(self, expr: dict):
        op, args = expr["op"], expr.get("args", [])
        if op == "literal" and expr["type"] == "boolean":
            return lambda env: expr["value"]
        if op == "ref":
            term = self.term(expr)
            if term.kind != "boolean":
                raise Unproved
            self.observe(term)
            return term.evaluate
        if op in {"missing", "is_null"}:
            term = self.term(args[0])
            self.observe(term)
            target = ABSENT if op == "missing" else None
            return lambda env: term.evaluate(env) is target
        if op == "not":
            predicate = self.predicate(args[0])
            return lambda env: not predicate(env)
        if op in {"and", "or"}:
            children = [self.predicate(arg) for arg in args]
            aggregate = all if op == "and" else any
            return lambda env: aggregate(child(env) for child in children)
        if op == "if":
            condition, yes, no = (self.predicate(arg) for arg in args)
            return lambda env: yes(env) if condition(env) else no(env)
        if op == "in":
            left = self.term(args[0])
            predicates = [self.comparison("eq", left, self.term(arg)) for arg in args[1:]]
            return lambda env: any(predicate(env) for predicate in predicates)
        if op not in {"eq", "ne", "lt", "le", "gt", "ge"}:
            raise Unproved
        return self.comparison(op, *(self.term(arg) for arg in args))

    def domain(self, name: str) -> list:
        field = self.inputs[name]
        kind = field.format or field.type
        values = []
        if not field.required:
            values.append(ABSENT)
        if field.nullable:
            values.append(None)
        if field.enum:
            minimum = self.definition["constraints"].get(name, {}).get("minimum")
            return values + [
                Decimal(value) if kind == "decimal" else value
                for value in field.enum
                if minimum is None or value >= minimum
            ]
        if kind == "integer":
            lower, upper = self.interval(name)
            cuts = {lower}
            for point in self.constants[name]:
                cuts.update(value for value in (point, point + 1) if lower <= value <= upper)
            return values + sorted(cuts)
        if kind == "boolean":
            return values + [False, True]
        if kind == "string":
            observed = sorted(self.constants[name])
            other = ""
            while other in self.constants[name]:
                other += "a"
            return values + observed + [other]
        # Other types can participate only in presence predicates unless finite.
        return values + [PRESENT]

    def valid_witness(self, env: dict, program) -> bool:
        raw = {}
        for name, field in self.inputs.items():
            value = env.get(name, PRESENT if field.required else ABSENT)
            if value is ABSENT:
                continue
            if value is PRESENT:
                minimum = self.definition["constraints"].get(name, {}).get("minimum")
                value = _example_value(field, minimum, nonnull=name in env)
            elif isinstance(value, Decimal):
                value = format(value, "f")
            raw[name] = value
        try:
            program.input_environment(raw)
        except Failure:
            return False
        return True


def _example_value(field, minimum=None, *, nonnull=False):
    if field.nullable and not nonnull:
        return None
    if field.enum:
        candidates = [v for v in field.enum if minimum is None or v >= minimum]
        return min(candidates, key=lambda item: len(str(item)), default=None)
    if field.type == "object":
        return {child.name: _example_value(child) for child in field.properties if child.required}
    if field.type == "array":
        return []
    if field.type == "integer":
        return max(0, minimum) if minimum is not None else 0
    if field.type == "number":
        return 0
    if field.type == "boolean":
        return False
    return {"date": "2000-01-01", "decimal": "0.0"}.get(field.format, "")


def _compare(op: str, left, right) -> bool:
    if op == "eq":
        return left == right
    if op == "ne":
        return left != right
    if op == "lt":
        return left < right
    if op == "le":
        return left <= right
    if op == "gt":
        return left > right
    return left >= right


def analyze(program) -> dict:
    result = {
        "status": "proven",
        "analyzer": ANALYZER,
        "issues": [],
        "otherwise_reachable": None,
    }
    if program.definition["table"] is None:
        return result
    proof = Proof(program)
    predicates = {}
    for row in program.rows:
        try:
            predicates[row["id"]] = proof.predicate(row["when"])
        except Unproved:
            continue
    names = sorted(proof.constants)
    domains = [proof.domain(name) for name in names]
    witnesses = prod(map(len, domains))
    if (
        witnesses > MAX_WITNESSES
        or witnesses * max(1, len(predicates)) > MAX_PROOF_CHECKS
        or not predicates
        and program.rows
    ):
        result["status"] = "inconclusive"
        return result
    all_supported = proof.total and len(predicates) == len(program.rows)
    reached = set()
    witnessed = set()
    overlapping = set()
    otherwise_abstract = False
    otherwise_witness = False
    for values in product(*domains):
        env = dict(zip(names, values, strict=True))
        hits = {name for name, predicate in predicates.items() if predicate(env)}
        reached.update(hits)
        otherwise_abstract |= not hits
        if not proof.total:
            continue
        new_hits = hits - witnessed
        new_overlap = len(hits) > 1 and hits - overlapping
        new_otherwise = all_supported and not hits and not otherwise_witness
        if not (new_hits or new_overlap or new_otherwise):
            continue
        if proof.valid_witness(env, program):
            witnessed.update(hits)
            if len(hits) > 1:
                overlapping.update(hits)
            if not hits:
                otherwise_witness = True
    for name in predicates:
        if name not in reached:
            result["issues"].append(
                {
                    "code": "unreachable_decision",
                    "clause_id": name,
                    "message": "Ordinary row cannot match in the declared input domain.",
                }
            )
        if name in overlapping:
            result["issues"].append(
                {
                    "code": "ambiguous_decision",
                    "clause_id": name,
                    "message": "Ordinary row overlaps another row in the declared input domain.",
                }
            )
    if otherwise_witness:
        result["otherwise_reachable"] = True
    elif all_supported and not otherwise_abstract:
        result["otherwise_reachable"] = False
    if result["issues"]:
        result["status"] = "defect"
    elif (
        not all_supported or reached != witnessed or (otherwise_abstract and not otherwise_witness)
    ):
        result["status"] = "inconclusive"
    return result
