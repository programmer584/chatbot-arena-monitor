# Use an official Python runtime as a parent image
FROM python:3.10-slim

# Set the working directory to /app
WORKDIR /app

# Copy the requirements file and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the source code into the container at /app/src
COPY src/ ./src

# Create the data directory for the state file
# Ensure the default user (nobody in slim image is often uid 65534) can write
RUN mkdir /app/data && chown 65534:65534 /app/data
# Optional: Switch to a non-root user for better security (use the uid assigned above)
USER 65534

# Define environment variable defaults (can be overridden at runtime)
ENV CHECK_INTERVAL_SECONDS=14400

# Command to run the application when the container starts
CMD ["python", "src/main.py"]

# Volume for persistent data (state file)
VOLUME /app/data