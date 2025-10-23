# MCP Agent Project

This repository is organized for the 4-week plan (MCP + RAG + n8n + Docker).  
Start with **Week 1** tasks inside `mcp-server/`.

## Structure
```
mcp-agent-project/
├─ mcp-server/          # Flask MCP server (Week 1)
├─ rag/                 # RAG indexing/retrieval scripts (Week 2)
├─ n8n/                 # Notes/config for n8n workflow (Weeks 2–3)
├─ .vscode/             # VS Code launch & tasks
├─ docker-compose.yml   # Orchestration (Week 4)
└─ README.md
```

## Quickstart (Week 1 – MCP in Docker)
1. Open this folder in **VS Code**.
2. Build the MCP image:
   ```bash
   docker build -t mcp-server:dev ./mcp-server
   ```
3. Run it:
   ```bash
   docker run --rm -p 5000:5000 --name mcp mcp-server:dev
   ```
4. Test:
   - http://localhost:5000/
   - http://localhost:5000/health

Use `.vscode/launch.json` to run and debug the Flask app **without Docker** if you prefer during development.
