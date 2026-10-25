# OpenTelemetry Collector demo

The companion project for Dash0's
[OpenTelemetry Collector guide](https://www.dash0.com/guides/opentelemetry-collector).
You build a Collector pipeline that takes three signals from three different
sources and sends each one to an open-source backend, with an optional copy
to Dash0.

| Signal  | Source                                                         | Collector receiver | Backend                    | Where to look                                |
| ------- | -------------------------------------------------------------- | ------------------ | -------------------------- | -------------------------------------------- |
| Traces  | Caddy and a Flask app, both instrumented with OpenTelemetry    | `otlp`             | Jaeger                     | http://localhost:16686                       |
| Logs    | Caddy's JSON logs, shipped by Docker's Fluentd logging driver  | `fluent_forward`   | Data Prepper ▶ OpenSearch  | http://localhost:5601 (OpenSearch Dashboards) |
| Metrics | The host's CPU, memory, disk and network                       | `host_metrics`     | Prometheus                 | http://localhost:8090 (Perses)               |

```text
loadgen ─▶ Caddy :8080 ─▶ app (Flask + OTel SDK)
             │    │          │
             │    └──────────┴─ OTLP ─────────────────────────────▶ ┌───────────┐ ─▶ Jaeger
             │                                                      │           │
             └─ stdout ─▶ Docker Fluentd driver ──forward──────────▶ │ Collector │ ─OTLP─▶ Data Prepper ─▶ OpenSearch ─▶ OpenSearch Dashboards
                                                                    │           │
host /proc, /sys ───────────────────────────────────── scrape ────▶ └───────────┘ ─OTLP─▶ Prometheus ─▶ Perses
                                                                          │
                                                                          └──────▶ Dash0 (optional)
```

Caddy traces each request it proxies and writes the trace and span IDs into
its access logs. The Collector parses those logs, so each log record links to
the trace it belongs to.

## Branches

- `main` is the starting point. The app, Caddy, a load generator and the
  backends run, and the `otelcol` service mounts an `otelcol.yaml` with no
  pipelines yet. A Collector needs at least one pipeline, so until you add
  one, it exits at startup, the app logs `Failed to export traces to
  otelcol:4317`, and Caddy logs `traces export` errors. OpenSearch Dashboards
  already has a `caddy-logs` index pattern and a dashboard, which fill in once
  the Collector sends logs.
- `final` is the finished pipeline. Each commit on it is one step of the
  guide, so `git log --oneline main..final` lists the steps and
  `git diff main..final` shows everything the guide adds.

## Requirements

- Docker with Docker Compose v2
- Linux, or Docker Desktop on macOS or Windows. On Docker Desktop, the host
  metrics describe Docker's Linux VM rather than your machine.

## Run it

```bash
git clone <this repository>
cd <repository>
docker compose up -d --build
```

On `final`, copy `.env.example` to `.env` first and fill in your Dash0
endpoint and auth token. To run without Dash0, remove `otlp_grpc/dash0` from
the three pipelines in `otelcol.yaml`.

Then open:

- Jaeger: http://localhost:16686, service `shop`
- OpenSearch Dashboards: http://localhost:5601, dashboard **Caddy access
  logs**, or **Discover** for single log records
- Perses: http://localhost:8090, project **Collector demo**, dashboard
  **Host metrics**
- The Collector's logs: `docker compose logs -f otelcol`

Stop everything with `docker compose down`.

## Things to try

- Check a config before you start it:

  ```bash
  docker compose run --rm --no-deps otelcol validate --config=/etc/otelcol-contrib/config.yaml
  ```

- Stop a backend with `docker compose stop jaeger` and watch the `otlp_grpc/jaeger`
  exporter retry in `docker compose logs -f otelcol`. Start it again with
  `docker compose start jaeger`.

## Notes

- Jaeger, Data Prepper and Prometheus have health checks, and the Collector
  starts only once all three pass. On a cold start, Data Prepper takes about
  a minute to become healthy.
- The Collector image has no shell, so the `otelcol` service has no container
  health check. Caddy's logging driver sets `fluentd-async: "true"`, so Caddy
  starts even if the Collector isn't listening yet.
- The Docker daemon, not a container, connects to the Fluentd logging driver's
  address. That's why the Collector publishes port 24224 on `127.0.0.1`.
- The network panel shows the Collector container's interfaces, not the
  host's. `/proc/net` follows the network namespace of the process reading it.
- TLS is off between containers. That's fine on a local Compose network and
  nowhere else.

## License

Apache-2.0. See [LICENSE](LICENSE).
