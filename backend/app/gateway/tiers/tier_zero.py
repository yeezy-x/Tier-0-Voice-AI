import ast
import math
import operator
import re
import time

from app.database.models import Document
from app.document.retriever import retrieve_chunks


MAX_EXPRESSION_LENGTH = 256
MAX_MAGNITUDE = 10**15
MAX_EXPONENT = 10

OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

WORDS_TO_OPERATORS = {
    "multiplied by": "*",
    "divided by": "/",
    "plus": "+",
    "minus": "-",
    "times": "*",
}

WORD_OPERATOR = re.compile(
    r"\b(" + "|".join(map(re.escape, WORDS_TO_OPERATORS)) + r")\b"
)

GROUPED_NUMBER = re.compile(
    r"(?<![\w.])[0-9]{1,3}(?:,[0-9]{3})+(?![\w.])"
)

DECIMAL_NUMBER = (
    r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"
)

PERCENT_OF = re.compile(
    rf"({DECIMAL_NUMBER})\s*(?:%|percent)\s+of\s+"
    rf"({DECIMAL_NUMBER})"
)


def _evaluate(node: ast.expr) -> int | float:

    if isinstance(node, ast.Constant):

        value = node.value

        if type(value) not in (int, float):
            raise ValueError("Invalid numeric value")

    elif isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:

        left = _evaluate(node.left)
        right = _evaluate(node.right)

        if isinstance(node.op, ast.Pow):
            if abs(right) > MAX_EXPONENT:
                raise ValueError("Exponent too large")

        value = OPERATORS[type(node.op)](left, right)

    elif isinstance(node, ast.UnaryOp) and type(node.op) in OPERATORS:

        value = OPERATORS[type(node.op)](
            _evaluate(node.operand)
        )

    else:
        raise ValueError("Unsupported expression")

    if type(value) not in (int, float):
        raise ValueError("Invalid result")

    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Non-finite result")

    if not -MAX_MAGNITUDE <= value <= MAX_MAGNITUDE:
        raise ValueError("Number outside supported range")

    return value


def safe_calculate(expression: str) -> int | float | None:

    expression = expression.strip()

    if not expression or len(expression) > MAX_EXPRESSION_LENGTH:
        return None

    try:
        tree = ast.parse(expression, mode="eval")

        return _evaluate(tree.body)

    except (
        SyntaxError,
        ValueError,
        ArithmeticError,
        RecursionError,
    ):
        return None


def handle_calculation(query: str) -> dict | None:
    normalized = query.lower().strip()
    if len(normalized) > MAX_EXPRESSION_LENGTH:
        return None
    expression = re.sub(
        r"^(what is|calculate|compute|find)\s+",
        "",
        normalized,
    ).rstrip("?. ")
    expression = expression.translate(
        str.maketrans("×÷−", "*/-")
    )
    expression = WORD_OPERATOR.sub(
        lambda match: WORDS_TO_OPERATORS[match[0]],
        expression,
    )
    expression = GROUPED_NUMBER.sub(
        lambda match: match[0].replace(",", ""),
        expression,
    )
    percent_match = PERCENT_OF.fullmatch(expression)
    if percent_match:
        percentage, amount = percent_match.groups()
        expression = (
            f"({percentage} / 100) * ({amount})"
        )
    else:
        has_math_signal = bool(
            re.search(
                r"[+\-*/%]",
                expression,
            )
        )
        if not has_math_signal:
            return None
        if not re.fullmatch(r"[0-9\s+\-*/().%]+",expression):
            return None

    result = safe_calculate(expression)

    if result is None:
        return None

    if isinstance(result, float) and result.is_integer():
        result = int(result)

    return {
        "answer": str(result),
        "strategy": "DETERMINISTIC_CALCULATION",
        "routing_reason": (
            "The mathematical expression was evaluated "
            "using a restricted Python AST evaluator."
        ),
    }

def handle_document_metadata(db, document_id):

    document = db.get(Document, document_id)

    if document is None:
        return None

    return {
        "answer": (
            f"Filename: {document.filename}\n"
            f"File size: {document.file_size} bytes\n"
            f"Pages: {document.page_count}\n"
            f"Processing status: {document.status}"
        ),
        "strategy": "DETERMINISTIC_METADATA_LOOKUP",
        "routing_reason": (
            "Information was retrieved directly "
            "from PostgreSQL document metadata."
        ),
        "sources": [],
        "requires_escalation": False,
    }



def _document_facts(content: str, field: str):

    term = re.escape(field.strip())

    heading_pattern = re.compile(
        rf"^(?:\d+(?:\.\d+)*\s+)?{term}\s*:?\s*$",
        re.IGNORECASE,
    )

    definition_pattern = re.compile(
        rf"^(?:[•*\-]\s*)?(?:the\s+)?{term}"
        rf"\s*(?::|[—–-])\s*(.+)$",
        re.IGNORECASE,
    )

    sentence_definition = re.compile(
        rf"^(?:the\s+)?{term}"
        rf"\s+(?:is defined as|refers to|means|"
        rf"describes|is|was|are|were)\s+(.+)$",
        re.IGNORECASE,
    )

    reverse_definition = re.compile(
        rf"^(.+?)\s+(?:is|was|are|were)\s+"
        rf"(?:called|known as|referred to as)\s+"
        rf"{term}[.!]?$",
        re.IGNORECASE,
    )

    content = re.sub(
        r"(\*\*|__|`)([^\n]+?)\1",
        r"\2",
        content,
    )

    lines = [
        line.strip()
        for line in content.splitlines()
        if line.strip()
    ]

    for index, line in enumerate(lines):

        if heading_pattern.fullmatch(line):

            if index + 1 < len(lines):

                following = lines[index + 1]

                if not re.match(
                    r"^(?:\d+(?:\.\d+)*\s+)?[A-Z][^.!?]{0,80}$",
                    following,
                ):
                    yield following, following

        match = definition_pattern.fullmatch(line)

        if match:
            value = match.group(1).strip()

            if value:
                yield value, line

        match = sentence_definition.fullmatch(line)

        if match:
            value = match.group(1).strip()

            if value:
                yield value, line

        match = reverse_definition.fullmatch(line)

        if match:
            value = match.group(1).strip()

            if value:
                yield value, line


def handle_document_lookup(db, query: str, document_id):

    normalized_query = " ".join(
        query.lower().strip().rstrip("?.").split()
    )

    field_query = re.fullmatch(
        r"(?:what\s+(?:is|was|are|were)|"
        r"explain|define|find|show(?:\s+me)?|"
        r"tell\s+me\s+about)\s+"
        r"(?:the\s+)?"
        r"([a-z0-9][a-z0-9 -]*?)"
        r"(?:\s+(?:mentioned|stated)\s+in\s+"
        r"(?:this|the)\s+(?:document|report|pdf))?",
        normalized_query,
    )

    if not field_query:
        return None

    document = db.get(Document, document_id)

    if document is None or document.status != "READY":
        return None

    field = field_query.group(1).strip()

    chunks = retrieve_chunks(db=db,query=field,document_id=document_id,limit=5)
    facts = {}
    for chunk in chunks:
        for value, excerpt in _document_facts(chunk["content"],field):
            key = value.rstrip(".!").casefold()
            facts.setdefault(
                key,
                (
                    value,
                    excerpt,
                    chunk["page_number"],
                ),
            )

    if len(facts) != 1:
        reason = (
            "Multiple distinct candidate answers were found."
            if facts
            else "No explicit answer was found in the retrieved passages."
        )

        return {
            "answer": (
                "I couldn't establish a single explicit "
                "answer from the document."
            ),
            "strategy": "DETERMINISTIC_DOCUMENT_RETRIEVAL",
            "routing_reason": reason,
            "sources": [],
            "requires_escalation": True,
        }

    value, excerpt, page_number = next(
        iter(facts.values())
    )

    return {
        "answer": value,
        "strategy": "DETERMINISTIC_DOCUMENT_RETRIEVAL",
        "routing_reason": (
            "An explicitly stated answer was extracted "
            "from a retrieved document passage."
        ),
        "sources": [
            {
                "document_id": str(document.id),
                "filename": document.filename,
                "page_number": page_number,
                "excerpt": excerpt[:500],
            }
        ],
        "requires_escalation": False,
    }


def execute_tier_zero(db, query: str, document_id=None):
    start_time = time.perf_counter()
    result = None
    if re.search(r"\d", query):
        result = handle_calculation(query)
    if result is None and document_id:
        metadata_keywords = (
            "file name",
            "filename",
            "page count",
            "number of pages",
            "file size",
            "processing status",
        )
        if any(keyword in query.lower() for keyword in metadata_keywords):
            result = handle_document_metadata(db,document_id)

    if result is None and document_id:
        result = handle_document_lookup(db,query,document_id)
    if result is None:
        result = {
            "answer": (
                "This query requires additional reasoning."
            ),
            "strategy": "TIER_ZERO_UNSUPPORTED",
            "routing_reason": (
                "No supported deterministic operation "
                "matched the query."
            ),
            "sources": [],
            "requires_escalation": True,
        }

    latency = (time.perf_counter() - start_time) * 1000

    return {
        "answer": result["answer"],
        "tier": "TIER_0",
        "strategy": result["strategy"],
        "model": None,
        "llm_calls": 0,
        "input_tokens": None,
        "output_tokens": None,
        "estimated_cost": 0.0,
        "latency_ms": round(latency, 2),
        "routing_reason": result["routing_reason"],
        "sources": result.get("sources", []),
        "requires_escalation": result.get(
            "requires_escalation",
            False,
        ),
    }