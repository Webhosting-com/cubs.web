# Switching on the locked members' gate

1. beehiiv → Settings → Integrations (API) → create an API key. Copy it. Don't send it to anyone (including Claude).
2. Make a free account at dash.cloudflare.com → Workers & Pages → Create → "Hello World" worker. Name it `tab-gate`. Deploy.
3. Edit code → replace everything with the contents of `worker.js` → Deploy.
4. Worker → Settings → Variables and secrets:
   - Secret `BEEHIIV_API_KEY` = the key from step 1
   - Text `PUB_ID` = `pub_214ddf20-16ad-43dc-b8b3-41c0a6789271`
   - Text `ALLOW_ORIGIN` = `https://theaudiobox.co.uk`
5. Copy the worker's address (e.g. `https://tab-gate.yourname.workers.dev`) and send it to Claude. It goes into `GATE_API` in index.html and the gate becomes a real check.
