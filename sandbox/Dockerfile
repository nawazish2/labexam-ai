# Code sandbox: go-judge plus the compilers students use in the lab (C, C++, Java, Python),
# and numpy, pandas and scikit-learn for the Python ML labs (Debian's own builds, so no pip).
# go-judge runs every program in its own namespace with no network and with
# CPU time, wall time, memory and process limits. It supports cgroup v1 and v2,
# so it works on Docker Desktop (Windows, macOS), OrbStack and current Linux.
# Every image here is built for both Intel/AMD and Apple Silicon (arm64).
FROM criyle/go-judge:v1.13.3 AS go-judge

FROM debian:trixie-slim
# The JDK's install scripts expect the man page folder, which slim images leave out
RUN mkdir -p /usr/share/man/man1 \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
        gcc g++ libc6-dev python3 openjdk-21-jdk-headless \
        python3-numpy python3-pandas python3-sklearn \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt
COPY --from=go-judge /opt/go-judge /opt/mount.yaml /opt/
EXPOSE 5050
ENTRYPOINT ["./go-judge"]
