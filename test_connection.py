import os
from openai import OpenAI

def main():
    print("Testing OpenAI API Connection")
    print("=" * 30)
    
    # Load environment variables
    from dotenv import load_dotenv
    load_dotenv()
    
    # Get API key
    api_key = os.getenv("OPENAI_API_KEY")
    print(f"API Key: {'*' * 8 + api_key[-4:] if api_key else 'Not found'}")
    
    if not api_key:
        print("❌ Error: OPENAI_API_KEY not found in environment variables")
        return
    
    # Test API connection
    try:
        client = OpenAI(api_key=api_key)
        print("\nSending test request to OpenAI...")
        
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": "Say 'Hello, World!'"}],
            max_tokens=5
        )
        
        print("✅ Success! Received response:")
        print(response.choices[0].message.content)
        
    except Exception as e:
        print("\n❌ Error:")
        print(f"Type: {type(e).__name__}")
        print(f"Error: {str(e)}")

if __name__ == "__main__":
    main()
