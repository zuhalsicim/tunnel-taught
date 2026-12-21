# Copyright 2026 Zuhal Karadavut
# SPDX-License-Identifier: Apache-2.0
"""Every step of the agent as an OpenTelemetry span, written as one JSON line per span.

The names and attributes follow the OpenTelemetry conventions for generative AI (`gen_ai.*`), so the same
spans can go to any collector that reads OTLP. Here they go to a file, because a file is free, sits next to
the results it explains and can be read without a server."""
import json
from pathlib import Path

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult


class JsonLines(SpanExporter):
    """Appends each finished span to a file, or to a list when no file is given (the tests read that)."""

    def __init__(self, path: Path | None = None):
        self.path = path
        self.spans: list[dict] = []

    def export(self, spans: "list[ReadableSpan] | tuple[ReadableSpan, ...]") -> SpanExportResult:
        lines = [line(span) for span in spans]
        if self.path is None:
            self.spans += lines
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as file:
                for entry in lines:
                    file.write(json.dumps(entry) + "\n")
        return SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        pass


def line(span: ReadableSpan) -> dict:
    context = span.get_span_context()
    return {
        "trace": f"{context.trace_id:032x}",
        "span": f"{context.span_id:016x}",
        "parent": f"{span.parent.span_id:016x}" if span.parent else None,
        "name": span.name,
        "start": span.start_time,
        "ms": round(((span.end_time or 0) - (span.start_time or 0)) / 1e6, 1),
        "status": span.status.status_code.name,
        "attributes": dict(span.attributes or {}),
        "events": [{"name": event.name, **dict(event.attributes or {})} for event in span.events],
    }


def tracer(exporter: SpanExporter) -> trace.Tracer:
    """A tracer of its own, not the global one: two runs in one process can write to two files."""
    provider = TracerProvider(resource=Resource.create({"service.name": "tunnel-taught-pit-crew"}))
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return provider.get_tracer("tunnel_taught.pitcrew")
