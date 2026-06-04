# Observability Stack Setup: Telegen & Mirador-Core Integration

This repository contains the configuration, orchestration manifests, and instrumentation code to implement a unified, high-performance observability stack using **Telegen** and **Mirador-Core** from MiraStack Labs.

---

## Architecture Diagram

The diagram below details how telemetry signals flow from your Flask application to the backend storage engines:

```mermaid
graph TD
    subgraph Kubernetes Node
        App[Flask App Pod] -- OTLP Traces (gRPC:4317) --> Telegen[Telegen DaemonSet]
        App -- Scraped /metrics --> Telegen
        HostLogs[/var/log/pods] --> Telegen
    end

    Telegen -- OTLP Traces & Logs (4317) --> MC[Mirador-Core Gateway]
    Telegen -- Remote Write Metrics (8428) --> VM[(VictoriaMetrics)]

    subgraph Monitoring Backend
        MC -- Write/Query Traces --> VT[(VictoriaTraces)]
        MC -- Write/Query Logs --> VL[(VictoriaLogs)]
        MC -- Query Metrics --> VM
        MC <--> Valkey[(Valkey Cache)]
        MC <--> Weaviate[(Weaviate Vector DB)]
    end
```

---

## Why This Architecture? (The "WHY")

Observability stacks often suffer from fragmentation, high resource overhead, and vendor lock-in. Below is the rationale behind every component and design decision in this repository:

### 1. Why Telegen?
* **Unified Telemetry Collection**: Traditionally, gathering metrics, logs, and traces requires deploying three separate agents (e.g., Prometheus Node Exporter, FluentBit/Promtail, and OpenTelemetry Collector). **Telegen** consolidates these into a single agent, significantly reducing CPU, RAM, and maintenance footprint on each cluster node.
* **eBPF-Ready Capabilities**: Telegen leverages eBPF (Extended Berkeley Packet Filter) to capture deep kernel and network-level telemetry without requiring invasive codebase modifications.
* **Native OTel & Prometheus Support**: It seamlessly bridges standard protocols (exporting logs/traces via OTLP and metrics via Prometheus Remote Write).

### 2. Why Mirador-Core?
* **Unified Query & Routing Gateway**: Instead of pointing dashboards (like Grafana) to separate data sources, Mirador-Core acts as a single REST API gateway that translates queries and routes them to the correct storage engine based on intent.
* **AI-Powered Root Cause Analysis (RCA)**: Built with **MIRA** (Mirador Intelligent Research Assistant), it correlates metrics, logs, and traces during incidents to construct explanation narratives and determine root causes automatically.
* **Sovereign & Air-Gapped Deployment**: Unlike SaaS observability tools (Datadog, New Relic), Mirador-Core runs entirely within your sovereign environment, maintaining privacy and security.

### 3. Why VictoriaMetrics Stack (VM, VL, VT)?
* **Resource Efficiency**: VictoriaMetrics, VictoriaLogs, and VictoriaTraces offer up to **10x lower RAM and CPU consumption** compared to alternatives like Loki, Tempo, Elasticsearch, or Thanos.
* **LogsQL & Metrics Compatibility**: VictoriaLogs uses **LogsQL**, a simple pipe-based command line query language, while VictoriaMetrics is fully compatible with Prometheus PromQL.

### 4. Why DaemonSet for Telegen?
* **Node-Level Efficiency**: Instead of running Telegen as a sidecar container in every application Pod (which duplicates agents and wastes resources), we deploy it as a **DaemonSet** (one pod per node).
* **Downward API Integration**: We map the host node's IP to the application container via the `status.hostIP` field. The Flask app then sends traces directly to `http://$(HOST_IP):4317`. This keeps OTLP export traffic strictly local to the node, avoiding cross-network hops.

---

## Code Walkthrough & Modifications

### 1. Dependency Instrumentation ([requirements.txt](file:///c:/Users/arnab/OneDrive/Desktop/Project_Archieve/Observability_Stack_Setup/requirements.txt))
We added the following core Python libraries:
* `opentelemetry-api` & `opentelemetry-sdk`: Core OpenTelemetry libraries to handle trace generation.
* `opentelemetry-instrumentation-flask`: Automated tracing hooks for Flask route handling.
* `opentelemetry-exporter-otlp`: Module to package and ship traces in standard OTLP format via gRPC.

### 2. Application Tracing ([app.py](file:///c:/Users/arnab/OneDrive/Desktop/Project_Archieve/Observability_Stack_Setup/app.py))
We configured the tracer provider using standard OpenTelemetry SDK constructs:
```python
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource

# Define service resource tags
resource = Resource.create(attributes={"service.name": "observability-app"})

# Configure TracerProvider
provider = TracerProvider(resource=resource)
# BatchSpanProcessor batches trace spans to minimize networking latency
processor = BatchSpanProcessor(OTLPSpanExporter()) 
provider.add_span_processor(processor)
trace.set_tracer_provider(provider)
```

### 3. Kubernetes Local Storage Stack ([observability-stack.yaml](file:///c:/Users/arnab/OneDrive/Desktop/Project_Archieve/Observability_Stack_Setup/k8s_manifest/observability-stack.yaml))
* **VictoriaMetrics / Logs / Traces**: Configured as single-node deployments using lightweight Docker images.
* **Valkey & Weaviate**: Provisioned as backing dependencies for Mirador-Core to cache query plans and run vector correlation for RCA.
* **Telegen ConfigMap**: Sets up OTLP exporter endpoints pointing to `mirador-core:4317` and enables metrics/logs pipelines.

### 4. Helm Deployment ([deployment.yaml](file:///c:/Users/arnab/OneDrive/Desktop/Project_Archieve/Observability_Stack_Setup/observability-app/templates/deployment.yaml))
Injected the host node IP dynamically:
```yaml
env:
  - name: HOST_IP
    valueFrom:
      fieldRef:
        fieldPath: status.hostIP
  - name: OTEL_EXPORTER_OTLP_ENDPOINT
    value: "http://$(HOST_IP):4317"
```

---

## How to Deploy and Use the Stack

### 1. Apply the Observability Infrastructure
Deploys VictoriaMetrics, Valkey, Weaviate, Mirador-Core, and Telegen in the `monitoring` namespace:
```bash
kubectl apply -f k8s_manifest/observability-stack.yaml
```

### 2. Build the Application Image
Build the Flask application Docker container:
```bash
docker build -t app-observability-app:latest .
```

### 3. Deploy the Application Chart
Install the application using Helm:
```bash
# Easiest option to upgrade existing resources:
helm upgrade --install app ./observability-app
```

### 4. Generate Telemetry Signals
Generate metrics, logs, and traces by hitting the application endpoints:
```bash
# Port-forward the Flask app
kubectl port-forward svc/app-observability-app 5000:5000

# Hit endpoints to generate telemetry
curl http://localhost:5000/
curl http://localhost:5000/error
curl http://localhost:5000/metrics
```

### 5. Access the Dashboards & Interfaces
Port-forward the relevant service to browse the Web UIs locally:

* **Mirador-Core Gateway**:
  ```bash
  kubectl port-forward svc/mirador-core 8080:8080 -n monitoring
  ```
  Exposes the query interface and AI Root Cause Analysis API at [http://localhost:8080](http://localhost:8080).

* **VictoriaMetrics Web UI (Metrics)**:
  ```bash
  kubectl port-forward svc/victoriametrics 8428:8428 -n monitoring
  ```
  Explore metrics at [http://localhost:8428/select/vmui/](http://localhost:8428/select/vmui/).

* **VictoriaLogs Web UI (Logs)**:
  ```bash
  kubectl port-forward svc/victorialogs 9428:9428 -n monitoring
  ```
  Browse LogsQL query UI at [http://localhost:9428/select/vmui/](http://localhost:9428/select/vmui/).

* **VictoriaTraces Web UI (Traces)**:
  ```bash
  kubectl port-forward svc/victoriatraces 10428:10428 -n monitoring
  ```
  Explore distributed traces at [http://localhost:10428/select/vmui/](http://localhost:10428/select/vmui/).

---

## Querying Logs in VictoriaLogs (LogsQL)

Inside the VictoriaLogs Web UI, you can query your logs using **LogsQL**:

* **Show all logs**:
  ```logsql
  *
  ```
* **Search for standard errors**:
  ```logsql
  error
  ```
* **Search for our simulated error log message**:
  ```logsql
  "Simulated application error"
  ```
* **Get log records from the last 10 minutes**:
  ```logsql
  _time:10m
  ```

---

## Troubleshooting: ImagePullBackOff

Because `ghcr.io/mirastacklabs-ai/telegen:latest` and `ghcr.io/mirastacklabs-ai/mirador-core:latest` are hosted under a private package registry, you must configure a Docker Registry secret to pull these images:

1. Generate a GitHub PAT (Personal Access Token) with `read:packages` scope.
2. Create the secret:
   ```bash
   kubectl create secret docker-registry ghcr-secret \
     --docker-server=ghcr.io \
     --docker-username=<YOUR_GITHUB_USERNAME> \
     --docker-password=<YOUR_GITHUB_PAT> \
     -n monitoring
   ```
3. Update `k8s_manifest/observability-stack.yaml` to include the `imagePullSecrets` array under both Deployments:
   ```yaml
   spec:
     template:
       spec:
         imagePullSecrets:
           - name: ghcr-secret
   ```
