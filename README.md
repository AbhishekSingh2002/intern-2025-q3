# Q3: Basic Logging & Retries

Enhanced tweet generator with structured logging using structlog and exponential backoff retry logic for 5xx server errors.

## Features

- Structured JSON logging with request IDs
- Exponential backoff with jitter for 5xx errors
- Configurable retry attempts
- Request/response timing
- Comprehensive error handling
- Unit tests with 100% coverage

## Setup

1. Clone this repository
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and add your Anthropic API key:
   ```
   ANTHROPIC_API_KEY=your_api_key_here
   ```
   Get a free API key from: https://console.anthropic.com/settings/keys

## Usage

Run the script to see sample tweets with logging:
```bash
python src/main.py
```

### Example Output
```json
{"event": "Starting tweet generation batch", "total_samples": 3, "level": "info", "timestamp": "2025-08-24T13:35:12.123456Z"}
{"event": "Processing sample 1", "config": {"topic": "artificial intelligence", "tone": "enthusiastic", "max_words": 25}, "level": "info", "timestamp": "2025-08-24T13:35:12.123456Z"}
{"event": "Starting tweet generation", "request_id": "req_1724513712_5678", "topic": "artificial intelligence", "tone": "enthusiastic", "max_words": 25, "level": "info", "timestamp": "2025-08-24T13:35:12.123456Z"}
...
```

## Logging

All requests and responses are logged with:
- Request ID for tracing
- Timing information
- Retry attempts and delays
- Error details
- Contextual information

## Retry Logic

- Retries only on 5xx server errors and timeouts
- Exponential backoff with jitter (capped at 60s)
- Configurable max retry attempts (default: 3)
- Non-server errors fail immediately
- Detailed logging of retry attempts

## Testing

Run the test suite with:
```bash
pytest src/tests/ -v
```

Test coverage report:
```bash
pytest --cov=src --cov-report=term-missing src/tests/
```

## Dependencies

- Python 3.8+
- requests
- python-dotenv
- structlog
- pytest (for testing)
