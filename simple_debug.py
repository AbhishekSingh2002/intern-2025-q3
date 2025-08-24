import sys
print("Python version:", sys.version)
print("Current directory:", __file__)
print("Environment variables:")
import os
for k, v in os.environ.items():
    if 'OPENAI' in k or 'PYTHON' in k or 'PATH' in k:
        print(f"{k}: {v}")
print("\nTrying to import OpenAI...")
try:
    from openai import OpenAI
    print("✅ OpenAI imported successfully")
    print("OpenAI version:", OpenAI.__version__)
except Exception as e:
    print("❌ Error importing OpenAI:", str(e))
