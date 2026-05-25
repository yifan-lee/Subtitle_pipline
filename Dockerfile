FROM python:3.12-slim

# Install ffmpeg for faster-whisper and curl for uv
RUN apt-get update && \
    apt-get install -y ffmpeg curl && \
    rm -rf /var/lib/apt/lists/*

# Install uv for fast dependency resolution
RUN curl -LsSf https://astral.sh/uv/install.sh | sh
ENV PATH="/root/.local/bin:${PATH}"

WORKDIR /app

# Copy the entire application
COPY . .

# Install python dependencies using uv
RUN uv pip install --system .

# Ensure data and outputs directories exist
RUN mkdir -p data outputs

# Default environment variables
ENV LLM_MODEL="gpt-4o-mini"
ENV GRADIO_SERVER_NAME="0.0.0.0"

# Expose port for Gradio UI
EXPOSE 1248

# Command to run the application (Gradio server)
CMD ["python", "main.py"]
