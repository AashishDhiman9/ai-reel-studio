from google import genai
from config import GEMINI_API_KEY, GEMINI_MODEL

client = genai.Client(api_key=GEMINI_API_KEY)

try:
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents="Write a one-sentence explanation of artificial intelligence."
    )

    print("\nGEMINI CONNECTION SUCCESSFUL!")
    print("Model:", GEMINI_MODEL)
    print("Response:", response.text)

except Exception as e:
    print("\nGEMINI CONNECTION FAILED!")
    print("Error:", e)
    