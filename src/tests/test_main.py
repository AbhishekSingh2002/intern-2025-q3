import pytest
import requests
from unittest.mock import patch, Mock, ANY
import time
import sys
import json
sys.path.append('..')
from main import TweetGenerator

@pytest.fixture
def generator():
    return TweetGenerator("test_api_key", max_retries=2)

def test_exponential_backoff(generator):
    delay1 = generator._exponential_backoff(0)
    delay2 = generator._exponential_backoff(1)
    delay3 = generator._exponential_backoff(2)
    
    assert delay1 < delay2 < delay3
    assert delay3 <= 60  # Cap at 60 seconds

def test_generate_tweet_success_first_try(generator):
    with patch('main.requests.post') as mock_post:
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            'candidates': [{
                'content': {
                    'parts': [{'text': 'AI is amazing! #AI #Tech'}]
                }
            }]
        }
        mock_post.return_value = mock_response
        
        tweet = generator.generate_tweet("AI", "excited", 20)
        assert "AI" in tweet
        assert mock_post.call_count == 1

def test_generate_tweet_retry_on_500(generator):
    with patch('main.requests.post') as mock_post:
        with patch('time.sleep'):  # Mock sleep to speed up tests
            # First call returns 500, second call succeeds
            responses = [Mock(), Mock()]
            responses[0].status_code = 500
            responses[0].raise_for_status.side_effect = Exception("Server Error")
            
            responses[1].status_code = 200
            responses[1].json.return_value = {
                'candidates': [{
                    'content': {
                        'parts': [{'text': 'AI tweet after retry'}]
                    }
                }]
            }
            
            mock_post.side_effect = responses
            
            tweet = generator.generate_tweet("AI", "excited", 20)
            assert "AI tweet after retry" in tweet
            assert mock_post.call_count == 2

def test_generate_tweet_max_retries_exceeded(generator):
    with patch('main.requests.post') as mock_post:
        with patch('time.sleep'):  # Mock sleep to speed up tests
            mock_response = Mock()
            mock_response.status_code = 500
            mock_response.raise_for_status.side_effect = Exception("Server Error")
            mock_post.return_value = mock_response
            
            with pytest.raises(Exception, match="Server Error"):
                generator.generate_tweet("AI", "excited", 20)
            
            assert mock_post.call_count == 3  # max_retries + 1

def test_generate_tweet_timeout_retry(generator):
    with patch('main.requests.post') as mock_post:
        with patch('time.sleep'):  # Mock sleep to speed up tests
            # First call times out, second call succeeds
            mock_post.side_effect = [
                requests.exceptions.Timeout("Request timed out"),
                Mock(
                    status_code=200, 
                    json=lambda: {
                        'candidates': [{
                            'content': {
                                'parts': [{'text': 'AI tweet after timeout'}]
                            }
                        }]
                    }
                )
            ]
            
            tweet = generator.generate_tweet("AI", "excited", 20)
            assert "AI tweet after timeout" in tweet
            assert mock_post.call_count == 2

def test_generate_tweet_non_retryable_error(generator):
    with patch('main.requests.post') as mock_post:
        error = requests.exceptions.RequestException("Non-retryable error")
        mock_post.side_effect = error
        
        with pytest.raises(Exception, match=str(error)):
            generator.generate_tweet("AI", "excited", 20)
        
        assert mock_post.call_count == 1  # Should not retry non-server errors
