"""Verify a published set-aside snapshot without rereading deferred bodies."""
from hashlib import md5, sha256

from sqlalchemy import text

from edgar_warehouse.mastering import checkpoint

COLUMNS = ("namespace", "value", "source_code", "reason", "probable_kind")

# Frame each UTF-8 value by byte length. NULL is distinct from an empty string.
FRAME = " || ".join(
    f"coalesce(octet_length(convert_to({column},'UTF8'))::text || ':' || {column}, '-1:')"
    for column in COLUMNS
)
ORDER = ', '.join(f'{column} COLLATE "C"' for column in COLUMNS[:3])
# Hash 256 groups independently so all serialized rows do not form one datum.
PUBLISHED = text(f"""
    with groups as (
        select left(md5(value), 2) as bucket, count(*) as rows,
               encode(sha256(convert_to(string_agg({FRAME}, '' order by {ORDER}), 'UTF8')), 'hex') as digest
        from silver.set_aside
        group by left(md5(value), 2)
    )
    select coalesce(sum(rows), 0)::bigint as rows,
           encode(sha256(convert_to(coalesce(string_agg(digest, '' order by bucket collate "C"), ''), 'UTF8')), 'hex')
               as digest
    from groups
""")

STEP = "set_aside"


def matching_count(silver, input_digest: str) -> int | None:
    """Reuse only if both the input and the published values still match."""
    last = checkpoint.held(silver, STEP, input_digest)
    if last is None:
        return None
    with silver.connect() as conn:
        actual = conn.execute(PUBLISHED).one()
    return actual.rows if actual.digest == last.output_digest else None


def remember(silver, input_digest: str, rows: dict) -> None:
    """Record the expected values after a successful write.

    Hash the delivered rows so a concurrent write cannot be recorded as this
    build's output. A missing receipt or a changed output invalidates reuse.
    """
    groups = {}
    for key in sorted(rows):
        row = rows[key]
        bucket = md5(row["value"].encode("utf-8"), usedforsecurity=False).hexdigest()[:2]
        if bucket not in groups:
            groups[bucket] = sha256()
        checksum = groups[bucket]
        for column in COLUMNS:
            value = row[column]
            if value is None:
                checksum.update(b"-1:")
                continue
            encoded = value.encode("utf-8")
            checksum.update(f"{len(encoded)}:".encode("ascii"))
            checksum.update(encoded)
    output_digest = sha256("".join(groups[bucket].hexdigest() for bucket in sorted(groups)).encode("ascii")).hexdigest()
    checkpoint.remember(silver, STEP, input_digest, output_digest)
