FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive \
    PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 python3-pip python3-venv \
        build-essential git make curl ca-certificates \
        iverilog verilator yosys gtkwave \
    && rm -rf /var/lib/apt/lists/*

# SymbiYosys (`sby`) is not packaged in Ubuntu 22.04.
# Install OSS CAD Suite and add its bin/ to PATH:
#   https://github.com/YosysHQ/oss-cad-suite-build/releases

WORKDIR /work
COPY pyproject.toml README.md ./
COPY src ./src
COPY tasks ./tasks
COPY tests ./tests
RUN python3 -m pip install --upgrade pip && python3 -m pip install -e ".[dev]"

ENTRYPOINT ["srl"]
CMD ["list"]
