"""Typed reference-data storage; business decisions belong to the RDM caller. Unbounded keys stay verbatim."""
from functools import lru_cache
from contextlib import contextmanager

from sqlalchemy import Column, Date, Integer, MetaData, Table, Text, and_, func, literal, text

from bezalel.control_contract import runs_on
from bezalel.database_types import ExactJSON, UTCDateTime


@lru_cache
def tables(dialect: str) -> dict[str, Table]:
    runs_on("rdm", dialect)
    metadata = MetaData(schema="rdm")
    words = Text()
    body = ExactJSON()
    moment = UTCDateTime()
    created = func.clock_timestamp()

    def text_column(name, *, nullable=False):
        return Column(name, words, nullable=nullable)

    def table(name, *columns):
        return Table(name, metadata, *columns)

    result = {}
    result["code_set"] = table("code_set", *(text_column(n) for n in
        ("code_set", "name", "definition", "authority", "steward")),
        Column("created_at", moment, nullable=False, server_default=created))
    result["code_set_version"] = table("code_set_version",
        *(text_column(n) for n in ("code_set", "version", "created_by")),
        Column("status", words, nullable=False, server_default=text("('draft')")),
        *(text_column(n, nullable=True) for n in ("supersedes", "approved_by", "approved_words", "sha256")),
        Column("evidence", body, nullable=False),
        Column("created_at", moment, nullable=False, server_default=created),
        *(Column(n, moment) for n in ("valid_from", "valid_to", "approved_at", "published_at")))
    result["code"] = table("code", *(text_column(n) for n in
        ("code_set", "version", "code", "label", "definition", "status")),
        text_column("parent_code", nullable=True), text_column("invalid_reason", nullable=True),
        Column("valid_from", Date), Column("valid_to", Date),
        text_column("value", nullable=True), text_column("unit", nullable=True),
        Column("properties", ExactJSON(none_as_null=True), nullable=True))
    result["code_label"] = table("code_label", *(text_column(n) for n in
        ("code_set", "version", "code", "language", "label", "kind", "source")))
    result["code_hierarchy_level"] = table("code_hierarchy_level", *(text_column(n) for n in
        ("code_set", "version", "name", "definition")), Column("depth", Integer, nullable=False))
    result["code_path"] = table("code_path", *(text_column(n) for n in
        ("code_set", "version", "code", "path", "label_path")),
        text_column("level", nullable=True), Column("depth", Integer, nullable=False))
    result["crosswalk_row"] = table("crosswalk_row", *(text_column(n) for n in
        ("from_set", "from_version", "from_code", "to_set", "to_version", "to_code", "match_type")),
        Column("evidence", body, nullable=False))
    result["code_set_usage"] = table("code_set_usage", *(text_column(n) for n in
        ("code_set", "version", "store", "object", "field", "match", "note")))
    result["code_set_hint"] = table("code_set_hint", *(text_column(n) for n in
        ("code_set", "version", "kind", "text")), Column("ordinal", Integer, nullable=False))
    return result


def scope(conn, table: Table, **values):
    """The rows these column values name."""
    return and_(*(table.c[name] == value for name, value in values.items()))


@contextmanager
def transaction(engine, *, write=True):
    """Reads share one observation."""
    with engine.connect() as conn:
        # A write observes the commit of an earlier publication after it takes the parent lock.
        conn = conn.execution_options(isolation_level="READ COMMITTED" if write else "REPEATABLE READ")
        with conn.begin():
            yield conn


def lock_code_set(conn, code_set: str):
    """Serialize publication and content writes on their durable parent row."""
    conn.execute(text("SELECT pg_advisory_xact_lock(hashtext('rdm.publish:' || :s))"), {"s": code_set}).close()


def clock(conn):
    """Database wall time, normalized to UTC by the connection setup."""
    from sqlalchemy import select, type_coerce

    return conn.scalar(select(type_coerce(func.clock_timestamp(), UTCDateTime())))


def code_context(conn, code_set, version, code):
    """One published reference code, without a dependency on another store."""
    from sqlalchemy import select

    base = tables(conn.dialect.name)["code"]
    metadata = MetaData()
    view = Table("code_context", metadata, *(Column(n, Text) for n in
        ("code_set", "version", "code", "label", "definition", "path", "label_path", "level", "parent_code", "invalid_reason", "code_status",
         "value", "unit")),
        Column("depth", Integer), Column("synonyms", ExactJSON()), Column("crosswalk", ExactJSON()),
        Column("properties", ExactJSON(none_as_null=True)),
        Column("code_valid_from", Date), Column("code_valid_to", Date),
        schema=base.schema)
    query = select(view).where(
        view.c.code_set == code_set, view.c.code == code, view.c.version == version)
    row = conn.execute(query).mappings().first()
    if row is None:
        return None
    result = dict(row)
    # Keep language ordering, which the view's flat synonym list cannot carry.
    labels = Table("code_label", MetaData(), *(Column(n, Text) for n in
        ("code_set", "version", "code", "language", "label", "kind")), schema=base.schema)
    predicate = and_(labels.c.code_set == code_set, labels.c.version == version,
                     labels.c.code == code, labels.c.kind == "synonym")
    ordered = [dict(row) for row in conn.execute(select(labels.c.language, labels.c.label).where(predicate)).mappings()]
    import bezalel_control
    import json
    result.update(json.loads(bezalel_control.prepare_reference_context(json.dumps(
        {"labels": ordered, "crosswalk": result["crosswalk"]}, ensure_ascii=False, allow_nan=False))))
    return result


def search_candidates(conn, code_set, version, words):
    """Full-text matches first, then labels that contain the words."""
    from sqlalchemy import select, union_all

    models = tables(conn.dialect.name)
    code, path, labels = (models[name] for name in ("code", "code_path", "code_label"))
    join_path = scope(conn, path, code_set=code.c.code_set, version=code.c.version, code=code.c.code)
    join_label = scope(conn, code, code_set=labels.c.code_set, version=labels.c.version, code=labels.c.code)

    def ranked(table):
        vector = func.to_tsvector(literal("simple"), table.c.label)
        query = func.websearch_to_tsquery(literal("simple"), words)
        return func.ts_rank_cd(vector, query), vector.op("@@")(query)

    rank, matches = ranked(code)
    direct = select(code.c.code, code.c.label, path.c.label_path,
        literal("label").label("matched_by"), literal(0.0).label("rank"), code.c.label.label("search_text")).select_from(code.join(path, join_path)).where(
            scope(conn, code, code_set=code_set, version=version), matches)
    rank, matches = ranked(labels)
    synonyms = select(code.c.code, code.c.label, path.c.label_path,
        literal("synonym").label("matched_by"), literal(0.0).label("rank"), labels.c.label.label("search_text")).select_from(
            labels.join(code, join_label).join(path, join_path)).where(
                scope(conn, labels, code_set=code_set, version=version), labels.c.kind == "synonym", matches)
    found = [dict(row) for row in conn.execute(union_all(direct, synonyms)).mappings()]
    if found:
        return found
    pattern = "%" + words.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    def contains(table):
        return table.c.label.ilike(pattern, escape="\\")
    direct = select(code.c.code, code.c.label, path.c.label_path, literal("label contains").label("matched_by"),
        literal(0.0).label("rank"), code.c.label.label("search_text")).select_from(code.join(path, join_path)).where(
            scope(conn, code, code_set=code_set, version=version), contains(code))
    synonyms = select(code.c.code, code.c.label, path.c.label_path, literal("synonym contains").label("matched_by"),
        literal(0.0).label("rank"), labels.c.label.label("search_text")).select_from(labels.join(code, join_label).join(path, join_path)).where(
            scope(conn, labels, code_set=code_set, version=version), labels.c.kind == "synonym", contains(labels))
    return [dict(row) for row in conn.execute(union_all(direct, synonyms)).mappings()]
