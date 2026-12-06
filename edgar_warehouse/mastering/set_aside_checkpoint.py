"""Verify a published set-aside snapshot without rereading deferred bodies."""
from hashlib import sha256

from sqlalchemy import text

COLUMNS = ("namespace", "value", "source_code", "reason", "probable_kind")

# Frame each UTF-8 value by byte length. NULL is distinct from an empty string.
FRAME = " || ".join(
    f"coalesce(octet_length(convert_to({column},'UTF8'))::text || ':' || {column}, '-1:')"
    for column in COLUMNS
)
ORDER = ', '.join(f'{column} COLLATE "C"' for column in COLUMNS[:3])
PUBLISHED = text(
    f"select count(*) as rows, encode(sha256(convert_to(coalesce(string_agg({FRAME}, '' order by {ORDER}), ''), "
    "'UTF8')), 'hex') as digest from silver.set_aside"
)


def matching_count(silver, input_digest: str) -> int | None:
    """Reuse only if both the input and the published values still match."""
    with silver.connect() as conn:
        expected = conn.scalar(text(
            "select output_digest from silver.set_aside_checkpoint where singleton and input_digest = :input"
        ), {"input": input_digest})
        if expected is None:
            return None
        actual = conn.execute(PUBLISHED).one()
        return actual.rows if actual.digest == expected else None


def remember(silver, input_digest: str, rows: dict) -> None:
    """Record the expected values after a successful write.

    Hash the delivered rows so a concurrent write cannot be recorded as this
    build's output. A missing receipt or a changed output invalidates reuse.
    """
    checksum = sha256()
    for key in sorted(rows):
        row = rows[key]
        for column in COLUMNS:
            value = row[column]
            if value is None:
                checksum.update(b"-1:")
                continue
            encoded = value.encode("utf-8")
            checksum.update(f"{len(encoded)}:".encode("ascii"))
            checksum.update(encoded)
    with silver.begin() as conn:
        conn.execute(text(
            "insert into silver.set_aside_checkpoint (singleton, input_digest, output_digest) "
            "values (true, :input, :output) on conflict (singleton) do update "
            "set input_digest = excluded.input_digest, output_digest = excluded.output_digest"
        ), {"input": input_digest, "output": checksum.hexdigest()})
