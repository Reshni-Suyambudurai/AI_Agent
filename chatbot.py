import asyncio
import json
import os
import sys

from dotenv import load_dotenv
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from mcp_manager import MCPManager


def log_error(context: str, exc: Exception) -> None:
    """Print a concise, structured error log for runtime troubleshooting."""
    print("\n[ERROR]")
    print(f"  context: {context}")
    print(f"  type: {type(exc).__name__}")
    print(f"  message: {exc}")

    status_code = getattr(exc, "status_code", None)
    if status_code is not None:
        print(f"  status_code: {status_code}")

    response_json = getattr(exc, "response_json", None)
    if response_json is not None:
        print(f"  response_json: {response_json}")

    print()


def clean_schema(schema: dict) -> dict:
    """Remove Pydantic-incompatible fields from JSON schema recursively."""
    
    if not isinstance(schema, dict):
        return schema
    
    # Allowed fields for Pydantic
    allowed_root = {"type", "properties", "required", "description", "items"}
    allowed_property = {"type", "description", "items", "enum", "default"}
    
    # Clean root level
    cleaned = {}
    for key, value in schema.items():
        if key in allowed_root:
            if key == "properties" and isinstance(value, dict):
                # Clean properties recursively
                cleaned[key] = {}
                for prop_name, prop_schema in value.items():
                    cleaned[key][prop_name] = clean_property(prop_schema)
            elif key == "items" and isinstance(value, dict):
                cleaned[key] = clean_property(value)
            else:
                cleaned[key] = value
    
    return cleaned


def clean_property(prop: dict) -> dict:
    """Clean individual property schema."""
    
    if not isinstance(prop, dict):
        return prop
    
    allowed = {"type", "description", "items", "enum", "default", "properties", "required"}
    
    cleaned = {}
    for key, value in prop.items():
        if key in allowed:
            if key == "properties" and isinstance(value, dict):
                cleaned[key] = {}
                for prop_name, prop_schema in value.items():
                    cleaned[key][prop_name] = clean_property(prop_schema)
            elif key == "items" and isinstance(value, dict):
                cleaned[key] = clean_property(value)
            else:
                cleaned[key] = value
    
    return cleaned


def is_valid_gemini_model_id(model_name: str) -> bool:
    """Validate Gemini API model-id format (not display name)."""
    normalized = model_name.strip()
    if normalized.startswith("models/"):
        normalized = normalized[len("models/"):]
    return normalized.startswith("gemini-") and (" " not in normalized)


async def send_message_with_retry(
    chat,
    payload,
    timeout_seconds: float,
    retry_count: int,
    context: str,
):
    """Send a message with timeout and bounded retries."""
    attempts = max(0, retry_count) + 1
    last_exc = None

    for attempt in range(1, attempts + 1):
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(chat.send_message, payload),
                timeout=timeout_seconds,
            )
        except Exception as exc:
            last_exc = exc
            if attempt < attempts:
                print(f"[WARN] {context} attempt {attempt}/{attempts} failed. Retrying...")
                await asyncio.sleep(17)
            else:
                raise last_exc

    raise RuntimeError(f"{context} failed unexpectedly")


async def count_input_tokens(client, model_name: str, text: str) -> int:
    """Count tokens for prompt-size enforcement."""
    token_model = model_name if model_name.startswith("models/") else f"models/{model_name}"
    response = await asyncio.to_thread(
        client.models.count_tokens,
        model=token_model,
        contents=text,
    )
    return int(getattr(response, "total_tokens", 0))


async def main():

    # ============================================================
    # 1. Load configuration
    # ============================================================

    CONFIG_PATH = "config.json"

    if not os.path.exists(CONFIG_PATH):
        sys.exit(f"Error: {CONFIG_PATH} not found.")

    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        config_data = json.load(f)

    model_name = config_data.get("model")
    if not model_name:
        sys.exit("Error: 'model' is missing in config.json")

    if not is_valid_gemini_model_id(model_name):
        sys.exit(
            "Error: Invalid Gemini model format in config.json. "
            "Use an API model ID like 'gemini-3.6-flash' or 'gemini-2.5-flash-lite', "
            "not a display name like 'Gemini 3.1 Flash Lite'."
        )


    # ============================================================
    # 2. Load environment variables and resolve provider key
    # ============================================================

    load_dotenv()

    is_gemini_model = model_name.lower().startswith("gemini")

    if is_gemini_model:
        api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not api_key:
            sys.exit(
                "Error: GEMINI_API_KEY (or GOOGLE_API_KEY) is missing in .env"
            )
    else:
        # Current implementation is Google GenAI specific and cannot run OpenAI/Groq models.
        # Fail fast with a clear message when model/provider do not match this code path.
        configured_key = os.getenv("GROQ_API_KEY")
        if configured_key:
            sys.exit(
                "Error: Non-Gemini model configured ('{}') with GROQ_API_KEY. "
                "This code currently supports Gemini models via google-genai only. "
                "Set model to a Gemini model (for example, gemini-3.6-flash) "
                "or implement a Groq/OpenAI client path."
                .format(model_name)
            )
        sys.exit(
            "Error: Unsupported model '{}'. This implementation supports Gemini models only."
            .format(model_name)
        )

    max_output_tokens = int(config_data.get("max_output_tokens", 1000))

    limits_config = config_data.get("limits", {})
    max_input_tokens = int(limits_config.get("max_input_tokens", 2000))
    max_total_tokens = int(
        limits_config.get("max_total_tokens", max_input_tokens + max_output_tokens)
    )

    runtime_config = config_data.get("runtime", {})
    request_timeout_seconds = float(runtime_config.get("request_timeout_seconds", 30))
    retry_count = int(runtime_config.get("retry_count", 2))


    # ============================================================
    # 3. Create Gemini client
    # ============================================================

    client = genai.Client(api_key=api_key)


    # ============================================================
    # 4. Start Playwright MCP
    # ============================================================

    mcp_manager = MCPManager("tools.json")

    try:
        await mcp_manager.start()
    except Exception as exc:
        log_error("MCP_STARTUP", exc)
        sys.exit("Error: Playwright MCP unavailable. Failing fast as configured.")


    # ============================================================
    # 5. Get tools from Playwright MCP
    # ============================================================

    mcp_tools = mcp_manager.get_tool_definitions()

    print(
        f"✓ Loaded {len(mcp_tools)} Playwright MCP tools"
    )


    # ============================================================
    # 6. Convert MCP tools → Gemini function declarations
    # ============================================================

    function_declarations = []

    for tool in mcp_tools:

        # Clean input_schema - remove Pydantic-incompatible fields
        input_schema = clean_schema(tool["input_schema"])

        declaration = types.FunctionDeclaration(
            name=tool["name"],
            description=tool["description"],
            parameters=input_schema
        )

        function_declarations.append(declaration)


    # Gemini expects tools inside a Tool object.
    gemini_tools = [
        types.Tool(
            function_declarations=function_declarations
        )
    ]


    # ============================================================
    # 7. Gemini generation configuration
    # ============================================================

    chat_config = types.GenerateContentConfig(

        system_instruction=config_data.get(
            "system_instruction"
        ),

        temperature=float(
            config_data.get("temperature", 0.7)
        ),

        max_output_tokens=max_output_tokens,

        top_p=float(
            config_data.get("top_p", 0.95)
        ),

        tools=gemini_tools
    )


    # ============================================================
    # 8. Create Gemini chat session
    # ============================================================

    chat = client.chats.create(
        model=model_name,
        config=chat_config
    )


    # ============================================================
    # 9. Start terminal chatbot
    # ============================================================

    print("=" * 60)
    print(f" Chatbot Active | Model: {model_name}")
    print(" Playwright MCP: Connected")
    print(" Type 'exit' or 'quit' to stop.")
    print("=" * 60)


    # ============================================================
    # 10. Chat loop
    # ============================================================

    try:

        while True:

            user_input = input("\nYou: ").strip()

            if not user_input:
                continue

            if user_input.lower() in ["exit", "quit"]:
                print("\nGoodbye!")
                break


            # ----------------------------------------------------
            # Send user message to Gemini
            # ----------------------------------------------------

            try:
                input_tokens = await count_input_tokens(
                    client,
                    model_name,
                    user_input,
                )
            except Exception as exc:
                log_error("TOKEN_COUNT", exc)
                print("Unable to count tokens for this prompt. Skipping prompt-level token enforcement.")
                input_tokens = None

            if input_tokens is not None:
                if input_tokens > max_input_tokens:
                    print(f"Input too large: {input_tokens} tokens. Limit is {max_input_tokens}.")
                    continue

                if input_tokens + max_output_tokens > max_total_tokens:
                    print(
                        "Input + max_output_tokens exceeds total limit: "
                        f"{input_tokens} + {max_output_tokens} > {max_total_tokens}."
                    )
                    continue

            try:
                response = await send_message_with_retry(
                    chat,
                    user_input,
                    request_timeout_seconds,
                    retry_count,
                    "GEMINI_SEND_MESSAGE",
                )
            except genai_errors.ClientError as exc:
                log_error("GEMINI_SEND_MESSAGE", exc)
                if getattr(exc, "status_code", None) == 404:
                    print("Model is unavailable. Update model in config.json (recommended: gemini-3.6-flash).")
                    break
                continue
            except Exception as exc:
                log_error("GEMINI_SEND_MESSAGE", exc)
                continue


            # ----------------------------------------------------
            # Agent/tool loop
            # ----------------------------------------------------

            while True:

                function_calls = response.function_calls

                # -----------------------------------------------
                # No tool requested → normal final answer
                # -----------------------------------------------

                if not function_calls:

                    print("\nBot:", response.text)
                    break


                # -----------------------------------------------
                # Gemini requested one or more tools
                # -----------------------------------------------

                function_responses = []

                for function_call in function_calls:

                    tool_name = function_call.name
                    tool_args = function_call.args or {}

                    print(
                        f"\n[Tool] {tool_name}"
                    )

                    print(
                        f"[Args] {tool_args}"
                    )


                    # -------------------------------------------
                    # Execute MCP tool
                    # -------------------------------------------

                    try:
                        result = await mcp_manager.call_tool(
                            tool_name,
                            tool_args
                        )
                    except Exception as exc:
                        log_error(f"MCP_TOOL_CALL:{tool_name}", exc)
                        result = {
                            "error": f"Tool call failed: {exc}"
                        }


                    # -------------------------------------------
                    # Send MCP result back to Gemini
                    # -------------------------------------------

                    function_response = (
                        types.Part.from_function_response(
                            name=tool_name,
                            response={
                                "result": result
                            }
                        )
                    )

                    function_responses.append(
                        function_response
                    )


                # -----------------------------------------------
                # Give tool results back to Gemini
                # -----------------------------------------------

                try:
                    response = await send_message_with_retry(
                        chat,
                        function_responses,
                        request_timeout_seconds,
                        retry_count,
                        "GEMINI_FUNCTION_RESPONSE",
                    )
                except genai_errors.ClientError as exc:
                    log_error("GEMINI_FUNCTION_RESPONSE", exc)
                    break
                except Exception as exc:
                    log_error("GEMINI_FUNCTION_RESPONSE", exc)
                    break


    finally:

        # ========================================================
        # Always clean up MCP
        # ========================================================

        try:
            await mcp_manager.cleanup()
        except Exception as exc:
            log_error("MCP_CLEANUP", exc)


# ================================================================
# Program entry point
# ================================================================

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nInterrupted by user.")
    except Exception as exc:
        log_error("APP_FATAL", exc)
        sys.exit(1)