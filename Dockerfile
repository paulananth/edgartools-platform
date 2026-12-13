# The one image: the loader, which runs a load's tasks (readiness, then load jobs) from a main commit.
# Built only by .github/workflows/loader-image.yml. Stage `engine` compiles the configured source engine's wheels with the Rust
# toolchain; stage `deps` installs the locked dependencies and those wheels into one virtual environment with uv. The image copies
# only that environment and the repository's code, so it carries no Rust toolchain, no uv and no build files.
FROM public.ecr.aws/docker/library/rust:1-slim-bookworm AS rust
FROM public.ecr.aws/docker/library/python:3.12-slim-bookworm AS engine
ENV RUSTUP_HOME=/usr/local/rustup CARGO_HOME=/usr/local/cargo PATH=/usr/local/cargo/bin:${PATH}
COPY --from=rust /usr/local/rustup /usr/local/rustup
COPY --from=rust /usr/local/cargo /usr/local/cargo
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/*
RUN python -m pip install --no-cache-dir "maturin>=1.7,<2"
COPY crates/source-contract /src/source-contract
RUN maturin build --release --locked --compatibility linux \
    --manifest-path /src/source-contract/Cargo.toml --out /wheels
COPY crates/control-contract /src/control-contract
RUN maturin build --release --locked --compatibility linux \
    --manifest-path /src/control-contract/Cargo.toml --out /wheels

FROM public.ecr.aws/docker/library/python:3.12-slim-bookworm AS deps
ENV PIP_NO_CACHE_DIR=1 UV_COMPILE_BYTECODE=0 UV_LINK_MODE=copy UV_NO_CACHE=1 UV_PROJECT_ENVIRONMENT=/opt/edgartools-venv
WORKDIR /app
RUN python -m pip install --upgrade --no-cache-dir pip uv
COPY pyproject.toml uv.lock README.md /app/
RUN uv sync --frozen --no-dev --extra s3 --extra mdm-runtime --extra mirror --no-install-project --no-install-package source-contract --no-install-package edgartools-control-core
COPY --from=engine /wheels /wheels
RUN uv pip install --python /opt/edgartools-venv/bin/python --no-deps /wheels/*.whl

FROM public.ecr.aws/docker/library/python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV VIRTUAL_ENV=/opt/edgartools-venv
ENV PATH="/opt/edgartools-venv/bin:${PATH}"

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates procps \
    && rm -rf /var/lib/apt/lists/*

COPY --from=deps /opt/edgartools-venv /opt/edgartools-venv

ARG COMMIT
RUN test -n "${COMMIT}"

WORKDIR /app
COPY edgar_warehouse /app/edgar_warehouse
COPY rules /app/rules
COPY sources /app/sources
COPY destination /app/destination
COPY arks /app/arks
COPY skills /app/skills

# The commit the image was built from, which readiness and the gate read in place of git.
RUN echo "${COMMIT}" > /app/COMMIT \
    && printf '#!/bin/sh\nexec python -c "import sys; from edgar_warehouse.cli import main; sys.exit(main())" "$@"\n' > /usr/local/bin/edgar-warehouse \
    && chmod +x /usr/local/bin/edgar-warehouse
ENV PYTHONPATH=/app EDGAR_WAREHOUSE=/usr/local/bin/edgar-warehouse
# The install loads read: the core with every ark under arks/ installed.
RUN edgar-warehouse ark assemble >/dev/null && test -f /app/install/rules/merge/policy.yaml \
    && test -f /app/install/rules/arks.yaml

ENTRYPOINT ["python", "/app/skills/data-operations/scripts/activity_worker.py"]
