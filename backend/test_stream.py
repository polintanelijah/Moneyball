import json
import unittest
from unittest.mock import patch

import httpx

import ollama


class TradeStreamTests(unittest.IsolatedAsyncioTestCase):
    async def test_ollama_chunks_are_forwarded_before_completion(self):
        requests = []

        def respond(request):
            requests.append(request)
            return httpx.Response(
                200,
                content=(
                    b'{"message":{"content":"Hello"},"done":false}\n'
                    b'{"message":{"content":" world"},"done":false}\n'
                    b'{"done":true}\n'
                ),
            )

        client_type = httpx.AsyncClient
        transport = httpx.MockTransport(respond)
        with patch.object(ollama.httpx, "AsyncClient", side_effect=lambda **kwargs: client_type(transport=transport, **kwargs)):
            stream = ollama.stream_trade("Test prompt")
            self.assertEqual(await anext(stream), {"type": "delta", "content": "Hello"})
            self.assertEqual(await anext(stream), {"type": "delta", "content": " world"})
            self.assertEqual(await anext(stream), {"type": "done"})
            with self.assertRaises(StopAsyncIteration):
                await anext(stream)

        self.assertTrue(json.loads(requests[0].content)["stream"])

    async def test_ollama_http_error_becomes_stream_error(self):
        client_type = httpx.AsyncClient
        transport = httpx.MockTransport(lambda request: httpx.Response(404, json={"error": "model not found"}))
        with patch.object(ollama.httpx, "AsyncClient", side_effect=lambda **kwargs: client_type(transport=transport, **kwargs)):
            events = [event async for event in ollama.stream_trade("Test prompt")]
        self.assertEqual(events, [{"type": "error", "message": "model not found"}])

    async def _events_with_transport_error(self, error_type):
        client_type = httpx.AsyncClient

        def fail(request):
            raise error_type("simulated", request=request)

        transport = httpx.MockTransport(fail)
        with patch.object(ollama.httpx, "AsyncClient", side_effect=lambda **kwargs: client_type(transport=transport, **kwargs)):
            return [event async for event in ollama.stream_trade("Test prompt")]

    async def test_slow_model_timeout_is_not_reported_as_unreachable(self):
        events = await self._events_with_transport_error(httpx.ReadTimeout)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["type"], "error")
        self.assertNotIn("Could not reach", events[0]["message"])
        self.assertIn("took too long", events[0]["message"])

    async def test_connection_refused_is_reported_as_unreachable(self):
        events = await self._events_with_transport_error(httpx.ConnectError)
        self.assertEqual(events, [{"type": "error", "message": "Could not reach Ollama. Make sure Ollama is running."}])

    async def test_client_waits_long_enough_for_a_cold_model_load(self):
        # A cold load plus prompt evaluation took over 120s on a 16 GB laptop.
        captured = {}
        client_type = httpx.AsyncClient
        transport = httpx.MockTransport(lambda request: httpx.Response(200, text='{"message":{"content":""},"done":true}\n'))

        def make_client(**kwargs):
            captured.update(kwargs)
            return client_type(transport=transport, **kwargs)

        with patch.object(ollama.httpx, "AsyncClient", side_effect=make_client):
            [event async for event in ollama.stream_trade("Test prompt")]
        timeout = httpx.Timeout(captured["timeout"])
        self.assertGreaterEqual(timeout.read, 300)
        self.assertLessEqual(timeout.connect, 10)


if __name__ == "__main__":
    unittest.main()
