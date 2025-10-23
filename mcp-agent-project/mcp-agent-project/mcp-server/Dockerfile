FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
EXPOSE 5000
CMD ["python", "app.py"]
# mcp-agent-project/mcp-agent-project/mcp-server/Dockerfile
# This Dockerfile sets up a Python environment for the MCP server application.
# It uses a slim version of Python 3.11, installs the required packages from requirements.txt,
# copies the application code into the container, exposes port 5000, and specifies the command to run the application.
# The application is expected to be a Flask or similar web server that listens on port 5000.
# The Dockerfile is designed to be lightweight and efficient, suitable for deployment in a containerized environment.
# The use of `--no-cache-dir` in the                                                            