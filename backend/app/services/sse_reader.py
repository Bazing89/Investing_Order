"""Reads the /api/chat SSE stream back into events, for code that watches a reply go by
(analytics, chat storage). Events can be split across chunks, so it buffers to a blank line."""

import json


class SseReader:
    def __init__(self) -> None:
        self._buffer = ""

    def feed(self, chunk: str | bytes) -> list[dict]:
        self._buffer += chunk.decode() if isinstance(chunk, bytes) else chunk
        found = []
        while "\n\n" in self._buffer:
            block, self._buffer = self._buffer.split("\n\n", 1)
            for line in block.splitlines():
                if line.startswith("data:"):
                    try:
                        event = json.loads(line[5:])
                    except ValueError:
                        continue
                    if isinstance(event, dict):
                        found.append(event)
        return found
