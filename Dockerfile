# --- Build Stage ---
FROM python:3.9-slim as builder

WORKDIR /app
COPY requirements.txt .
RUN pip install --user --no-cache-dir -r requirements.txt

# --- Final Stage ---
FROM python:3.9-slim

WORKDIR /app

# Copy only the necessary files
COPY --from=builder /root/.local /root/.local
COPY . .

# Set environment variables
ENV PATH=/root/.local/bin:$PATH
ENV FLASK_APP=app.py
ENV PYTHONUNBUFFERED=1

EXPOSE 8080

# Use a production-ready entrypoint
# In production, you would use: CMD ["gunicorn", "--bind", "0.0.0.0:8080", "app:app"]
CMD ["python", "app.py"]
