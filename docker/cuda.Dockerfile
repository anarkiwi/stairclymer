FROM nvidia/cuda:13.5.0-devel-ubuntu24.04 AS base
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-venv \
    && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv /venv
ENV PATH=/venv/bin:$PATH
WORKDIR /src
COPY pyproject.toml .
RUN pip install --no-cache-dir "cupy-cuda12x>=13" "cloudchaymber>=0.1.0" "jennings>=0.37.0" \
    "z3-solver>=4.12" numpy pytest pytest-xdist pytest-timeout

FROM base
COPY . /src
RUN pip install --no-cache-dir --no-deps -e .
CMD ["pytest", "-q", "tests/test_superopt.py"]
