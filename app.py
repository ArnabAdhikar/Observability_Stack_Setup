from flask import Flask, Response
from prometheus_client import Counter, generate_latest, REGISTRY
import logging
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.instrumentation.flask import FlaskInstrumentor

# Define service resource
resource = Resource.create(attributes={
    "service.name": "observability-app"
})

# Set up tracing provider and exporter
provider = TracerProvider(resource=resource)
processor = BatchSpanProcessor(OTLPSpanExporter())
provider.add_span_processor(processor)
trace.set_tracer_provider(provider)

REQUEST_COUNT = Counter(
    'http_request_total',
    'Total HTTP Requests',
    registry=REGISTRY
)

app = Flask(__name__)
FlaskInstrumentor().instrument_app(app)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

@app.route("/")
def hello():
    logging.info("Home page requested")
    REQUEST_COUNT.inc()
    return "Hello Observability"

@app.route("/metrics")
def metrics():
    return Response(generate_latest(REGISTRY), mimetype='text/plain; version=0.0.4')

@app.route("/error")
def error():
    logging.error("Simulated application error")
    return "Error generated"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)