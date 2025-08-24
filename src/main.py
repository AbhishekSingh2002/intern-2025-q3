import os
import time
import random
import logging
import structlog
import math
from typing import Optional, Dict, Any, List, Tuple
from dotenv import load_dotenv
from openai import OpenAI

structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.add_log_level,
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()

class RateLimiter:
    """Handles rate limiting with exponential backoff and jitter."""
    def __init__(self, min_interval: float = 2.0, max_interval: float = 60.0):
        self.min_interval = min_interval
        self.max_interval = max_interval
        self.last_request_time = 0
        self.consecutive_errors = 0
        
    def wait_for_next_request(self):
        """Wait until we can make the next request based on rate limits."""
        now = time.time()
        elapsed = now - self.last_request_time
        
        # Calculate backoff with jitter
        base_delay = min(
            self.min_interval * (2 ** min(self.consecutive_errors, 5)),
            self.max_interval
        )
        jitter = random.uniform(0.8, 1.2)  # Add some randomness
        delay = max(0, base_delay * jitter - elapsed)
        
        if delay > 0:
            time.sleep(delay)
            
        self.last_request_time = time.time()
        
    def on_error(self):
        """Call this when a rate limit error occurs."""
        self.consecutive_errors = min(self.consecutive_errors + 1, 10)  # Cap at 10
        
    def on_success(self):
        """Call this when a request succeeds."""
        self.consecutive_errors = max(0, self.consecutive_errors - 2)  # Recover quickly


class TweetGenerator:
    # List of models to try in order of preference
    MODEL_PRIORITY = [
        'gpt-4-turbo-preview',  # Best quality
        'gpt-3.5-turbo-0125',   # Good balance
        'gpt-3.5-turbo'         # Fastest
    ]
    
    def __init__(self, api_key: str, max_retries: int = 3):
        """
        Initialize the TweetGenerator with API key and configuration.
        
        Args:
            api_key: Your OpenAI API key
            max_retries: Maximum number of retry attempts for API calls
        """
        self.client = OpenAI(api_key=api_key)
        self.api_key = api_key
        self.max_retries = max_retries
        self.logger = logger
        self.rate_limiter = RateLimiter(min_interval=1.0, max_interval=30.0)
        self.current_model_index = 0
        self.model = self.MODEL_PRIORITY[self.current_model_index]
    
    def create_prompt(self, topic: str, tone: str, max_words: int) -> str:
        """Create a reusable prompt template for tweet generation."""
        return f"""
        Write a tweet about {topic} in a {tone} tone.
        Keep it under {max_words} words and make it engaging for social media.
        Include relevant hashtags if appropriate.
        """.strip()
    
    def _rotate_model(self) -> bool:
        """Rotate to the next available model.
        
        Returns:
            bool: True if rotated to a new model, False if no more models to try
        """
        if self.current_model_index < len(self.MODEL_PRIORITY) - 1:
            self.current_model_index += 1
            self.model = self.MODEL_PRIORITY[self.current_model_index]
            self.logger.warning("Switched to model", model=self.model)
            return True
        return False
    
    def _make_api_request(self, prompt: str, attempt: int = 1) -> str:
        """
        Make an API request to generate content with retry logic and model fallback.
        
        Args:
            prompt: The prompt to send to the API
            attempt: Current attempt number (for retries)
            
        Returns:
            Generated text content
            
        Raises:
            Exception: If max retries are exceeded or all models are exhausted
        """
        self.rate_limiter.wait_for_next_request()
        
        try:
            messages = [
                {"role": "user", "content": prompt}
            ]
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=0.7,
                max_tokens=150,
            )
            
            if not response.choices or not response.choices[0].message.content:
                raise ValueError("Empty response from API")
                
            self.rate_limiter.on_success()
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            self.rate_limiter.on_error()
            error_msg = str(e).lower()
            
            # Handle rate limits and retries
            if 'rate limit' in error_msg or attempt < self.max_retries:
                if attempt >= self.max_retries and not self._rotate_model():
                    self.logger.error("All retries and model fallbacks exhausted", 
                                   error=str(e), 
                                   attempt=attempt)
                    raise RuntimeError("Failed to generate tweet after multiple attempts. Please try again later.")
                
                # Exponential backoff with jitter
                delay = min(2 ** attempt + random.uniform(0, 1), 30)
                self.logger.warning(
                    f"API request failed (attempt {attempt}), retrying in {delay:.1f}s...",
                    error=str(e),
                    model=self.model
                )
                time.sleep(delay)
                return self._make_api_request(prompt, attempt + 1)
            
            # For other errors, check if we should try the next model
            if attempt >= self.max_retries and not self._rotate_model():
                raise  # Re-raise the error if we've exhausted all models and retries
                
            # Try with the next model
            self.logger.warning(
                f"Trying next model after error on {self.model}",
                error=str(e),
                next_model=self.MODEL_PRIORITY[min(self.current_model_index + 1, len(self.MODEL_PRIORITY) - 1)]
            )
            return self._make_api_request(prompt, attempt + 1)
    
    def generate_tweet(self, topic: str, tone: str, max_words: int) -> str:
        """
        Generate a tweet using the Gemini API with retry logic and structured logging.
        
        Args:
            topic: The topic for the tweet
            tone: The tone of the tweet (e.g., 'excited', 'informative', 'humorous')
            max_words: Maximum number of words for the tweet
            
        Returns:
            Generated tweet text
            
        Raises:
            Exception: If max retries are exceeded or a non-retryable error occurs
        """
        request_id = f"req_{int(time.time())}_{random.randint(1000, 9999)}"
        prompt = self.create_prompt(topic, tone, max_words)
        
        # Log the start of tweet generation
        self.logger.info(
            "Starting tweet generation",
            request_id=request_id,
            config={
                'topic': topic,
                'tone': tone,
                'max_words': max_words
            }
        )
        
        try:
            tweet = self._make_api_request(prompt)
            self.logger.info(
                "Tweet generated successfully",
                request_id=request_id,
                response_length=len(tweet),
                max_words=max_words
            )
            return tweet
            
        except Exception as e:
            self.logger.error(
                "Error generating tweet",
                request_id=request_id,
                error=str(e)
            )
            raise  # Re-raise the exception to be handled by the caller

def main():
    """Main function to demonstrate tweet generation with better error handling."""
    try:
        # Load environment variables from .env file
        env_path = os.path.join(os.path.dirname(__file__), '..', '.env')
        if not os.path.exists(env_path):
            raise FileNotFoundError(f"Environment file not found at: {env_path}")
            
        load_dotenv(env_path, override=True)
        
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key or api_key.startswith('your-') or len(api_key) < 10:
            raise ValueError("Invalid or missing OPENAI_API_KEY in .env file. Please get your API key from https://platform.openai.com/api-keys")
            
        # Test the API key by making a simple request
        try:
            test_client = OpenAI(api_key=api_key)
            test_response = test_client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": "Hello!"}],
                max_tokens=1
            )
            if not test_response.choices:
                raise ValueError("Empty response from OpenAI API")
        except Exception as e:
            raise ValueError(f"Failed to authenticate with OpenAI API: {str(e)}")
        
        # Example usage with rate limiting
        generator = TweetGenerator(api_key=api_key, max_retries=3)
        
        # Generate multiple tweets with rate limiting between them
        topics = [
            "artificial intelligence in healthcare",
            "renewable energy innovations",
            "space exploration technologies"
        ]
        
        for topic in topics:
            try:
                print(f"\nGenerating tweet about: {topic}")
                tweet = generator.generate_tweet(
                    topic=topic,
                    tone="informative",
                    max_words=50
                )
                print(f"\nGenerated Tweet:\n{'='*50}\n{tweet}\n{'='*50}")
                
                # Add a small delay between different topic generations
                time.sleep(2)
                
            except ValueError as ve:
                print(f"\n❌ Configuration error: {str(ve)}")
                print("Please check your .env file and API key settings.\n")
                break  # Stop on configuration errors
            except PermissionError as pe:
                print(f"\n🔒 Permission error: {str(pe)}")
                print("Please verify your API key permissions.\n")
                break  # Stop on permission errors
            except Exception as e:
                error_msg = str(e).split('\n')[0]  # Get first line of error
                print(f"\n⚠️ Error generating tweet about '{topic}': {error_msg}")
                print(f"Skipping to next topic...\n")
                time.sleep(2)  # Shorter delay for non-fatal errors
                continue
                
    except Exception as e:
        print(f"\nFatal error: {str(e)}")
        print("\nTroubleshooting tips:")
        print("1. Check that your OPENAI_API_KEY in .env is valid")
        print("2. Get a new API key from https://platform.openai.com/api-keys")
        print("3. Verify your internet connection")
        print("4. Check your API quota at https://console.mistral.ai/")
        print("5. Try again later if you've hit rate limits\n")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())
