# Code sandbox: go-judge plus the compilers students use in the lab.
# go-judge runs every program in its own namespace with no network and with
# CPU time, wall time, memory and process limits. It supports cgroup v1 and v2,
# so it works on Docker Desktop (Windows, macOS) and current Linux.
FROM criyle/go-judge:v1.13.3 AS go-judge

FROM debian:trixie-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc g++ libc6-dev python3 \
    && rm -rf /var/lib/apt/lists/*
# Java: add openjdk-21-jdk-headless above if the lab uses it.

WORKDIR /opt
COPY --from=go-judge /opt/go-judge /opt/mount.yaml /opt/
EXPOSE 5050
ENTRYPOINT ["./go-judge"]
