"""Cloudflare Python Worker shim: hands every request to the FastAPI app."""

from workers import WorkerEntrypoint

from contract_extraction.asgi import app


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        import asgi

        return await asgi.fetch(app, request, self.env)
