import json 
# os -> Read environment variables 
# Check whether config.json exists 
import os 
# This stops the program and displays an error message. 
import sys 
from dotenv import load_dotenv 
from google import genai 
from google.genai import types 
 
# 1. Load Environment Variables (.env) 
load_dotenv() 
api_key = os.getenv("GEMINI_API_KEY") 
 
if not api_key: 
    sys.exit("Error: GEMINI_API_KEY is missing. Add it to your .env file.") 
 
# 2. Load External Model Configuration (config.json) 
CONFIG_PATH = "config.json" 
if not os.path.exists(CONFIG_PATH): 
    sys.exit(f"Error: {CONFIG_PATH} not found.") 
 
# Opens the file in read mode and stores in the variable f. 
# It reads the JSON file and converts the JSON into a Python object, normally a dictionary. 
with open(CONFIG_PATH, "r", encoding="utf-8") as f: 
    config_data = json.load(f) 
 
# 3. Initialize Google GenAI Client 
client = genai.Client(api_key=api_key) 
 
# 4. Construct Generation Configuration from external parameters 
chat_config = types.GenerateContentConfig( 
    system_instruction=config_data.get("system_instruction"), 
    temperature=float(config_data.get("temperature", 0.7)), 
    max_output_tokens=int(config_data.get("max_output_tokens", 1000)), 
    top_p=float(config_data.get("top_p", 0.95)) 
) 
 
# 5. Create Multi-turn Chat Session 
model_name = config_data.get("model", "gemini-2.5-flash") 

# Creates a chat session. 
# The conversation history is associated with the chat session managed by the SDK/API. 
chat = client.chats.create( 
    model=model_name, # Tells the chat which Gemini model to use. 
    config=chat_config # Passes the configuration to the chat session. 
) 
# The chat session has now been created. 
 
print(f"==================================================") 
print(f" Chatbot Active | Model: {model_name}") 
print(f" Type 'exit' or 'quit' to end the session.") 
print(f"==================================================\n") 
 
# 6. Interactive Chat Loop with Streaming 
# Keep running this code until something explicitly breaks the loop 
while True: 
    try: 
        # This waits for the user to type something. 
        user_input = input("You: ").strip() 

        if not user_input: 
            continue 
             
        if user_input.lower() in ["exit", "quit"]: 
            print("\nExiting session. Goodbye!") 
            break 
 
        # flush -> Forces Python to display the text immediately 
        # instead of waiting for its output buffer. 
        print("\nBot: ", end="", flush=True) 
         
        # Streams tokens as they generate for low-latency feedback 
        response_stream = chat.send_message_stream(user_input) 

        for chunk in response_stream: 
            if chunk.text: 
                print(chunk.text, end="", flush=True) 

        print("\n") 
 
    except KeyboardInterrupt: 
        print("\nSession interrupted. Exiting.") 
        break 

    except Exception as e: 
        print(f"\n[Error]: {e}\n")