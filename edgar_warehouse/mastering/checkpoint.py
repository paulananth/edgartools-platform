"""What a repeatable build last read and wrote, so a build whose inputs have not changed writes nothing."""
from collections import namedtuple

from sqlalchemy import text

Held = namedtuple("Held", "output_digest result")


def held(silver, step: str, input_digest: str) -> Held | None:
    """The last build of `step` when it read exactly these inputs; None when it read others or never ran."""
    with silver.connect() as conn:
        row = conn.execute(text(
            "select output_digest, result from silver.build_checkpoint where step = :step and input_digest = :input"
        ), {"step": step, "input": input_digest}).first()
    return Held(*row) if row else None


def remember(silver, step: str, input_digest: str, output_digest: str, result: str | None = None) -> None:
    """Record what `step` read and what it wrote."""
    with silver.begin() as conn:
        conn.execute(text(
            "insert into silver.build_checkpoint (step, input_digest, output_digest, result) "
            "values (:step, :input, :output, :result) on conflict (step) do update "
            "set input_digest = excluded.input_digest, output_digest = excluded.output_digest, result = excluded.result"
        ), {"step": step, "input": input_digest, "output": output_digest, "result": result})
