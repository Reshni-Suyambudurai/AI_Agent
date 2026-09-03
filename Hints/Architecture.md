# Gemini + Playwright MCP Terminal AI Agent

## 1. Project Goal

The goal is to build a terminal chatbot where:

- **Gemini** acts as the brain/reasoning model.
- **Python** acts as the orchestrator.
- **MCP** provides a standard way to communicate with tools.
- **Playwright MCP** provides browser automation tools.
- **Playwright** controls the actual browser.

### Overall Architecture

```text
User
  |
  v
Python Terminal Chatbot
  |
  +----------------------+
  |                      |
  v                      v
Gemini                 MCPManager
  |                      |
  | Tool Call            v
  +-----------------> MCP Python SDK
                         |
                         | stdio
                         v
                  Playwright MCP
                         |
                         v
                     Playwright
                         |
                         v
                      Browser
```

---

# 2. Project Files

```text
AI_Agent/
|
+-- main.py
|     -> Main chatbot and Gemini agent loop
|
+-- mcp_manager.py
|     -> Connects to and manages Playwright MCP
|
+-- config.json
|     -> Gemini/model configuration
|
+-- tools.json
|     -> MCP server configuration
|
+-- .env
      -> Gemini API key
```

---

# 3. `.env`

Example:

```text
GEMINI_API_KEY=your_api_key_here
```

Purpose:

- Stores the Gemini API key outside the Python source code.
- `load_dotenv()` loads the values.
- `os.getenv("GEMINI_API_KEY")` reads the API key.

Flow:

```text
.env
 |
 v
load_dotenv()
 |
 v
os.getenv()
 |
 v
GEMINI_API_KEY
 |
 v
genai.Client()
```

---

# 4. `config.json`

Example:

```json
{
  "model": "gemini-2.5-flash",
  "system_instruction": "You are a helpful AI assistant. You can use the Playwright browser tools when necessary.",
  "temperature": 0.7,
  "max_output_tokens": 1000,
  "top_p": 0.95
}
```

This file contains **Gemini configuration**.

It does NOT contain the Playwright tools.

### Fields

| Field | Purpose |
|---|---|
| `model` | Gemini model to use |
| `system_instruction` | Instructions given to Gemini |
| `temperature` | Controls randomness |
| `max_output_tokens` | Maximum generated output |
| `top_p` | Controls token selection |

---

# 5. `tools.json`

Example:

```json
{
  "mcps": [
    {
      "name": "playwright",
      "type": "stdio",
      "command": "npx",
      "args": ["@playwright/mcp@latest"],
      "enabled": true
    }
  ]
}
```

This is **our application's MCP configuration**.

It tells Python:

> Start the Playwright MCP server using this command.

It does NOT define all Playwright tools.

The actual Playwright MCP server advertises its tools through MCP.

---

# 6. What is Playwright MCP?

This command:

```bash
npx @playwright/mcp@latest
```

starts the Playwright MCP server.

The layers are:

```text
Playwright MCP
      |
      v
Playwright
      |
      v
Browser
```

Playwright MCP exposes browser capabilities as MCP tools.

Examples include capabilities for:

```text
Navigation
Snapshots
Clicking
Typing
Screenshots
Tabs
Forms
Network
Storage
etc.
```

The exact tools are provided by the Playwright MCP server.

---

# 7. What Does `stdio` Mean?

In:

```json
"type": "stdio"
```

`stdio` means communication through:

```text
stdin  -> data sent TO the MCP server
stdout <- data received FROM the MCP server
stderr <- logs/errors
```

Conceptually:

```text
Python Agent
     |
     | stdin/stdout
     v
Playwright MCP
```

This is local process communication.

It does not require:

```text
localhost:3000
```

or another network port.

---

# 8. `main.py` Startup Flow

The application starts with:

```python
asyncio.run(main())
```

Then `main()` performs these steps:

```text
1. Load .env
       |
2. Get GEMINI_API_KEY
       |
3. Load config.json
       |
4. Create Gemini client
       |
5. Create MCPManager
       |
6. Start Playwright MCP
       |
7. Discover Playwright tools
       |
8. Convert MCP tools to Gemini tools
       |
9. Create Gemini chat session
       |
10. Start terminal loop
```

---

# 9. Step 1 — Load Environment Variables

```python
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
```

This loads:

```text
.env
 |
 v
GEMINI_API_KEY
 |
 v
Python
```

If the key is missing:

```python
if not api_key:
    sys.exit(...)
```

the program stops.

---

# 10. Step 2 — Load Gemini Configuration

```python
with open(CONFIG_PATH, "r", encoding="utf-8") as f:
    config_data = json.load(f)
```

The JSON is converted into a Python dictionary.

For example:

```json
{
  "model": "gemini-2.5-flash"
}
```

becomes:

```python
config_data["model"]
```

---

# 11. Step 3 — Create Gemini Client

```python
client = genai.Client(api_key=api_key)
```

This creates the Python client used to communicate with Gemini.

Important:

```text
GEMINI_API_KEY
      |
      v
Gemini API
```

The API key does NOT communicate with Playwright.

---

# 12. Step 4 — Create MCPManager

```python
mcp_manager = MCPManager("tools.json")
```

The manager is responsible for:

- Reading MCP configuration.
- Starting Playwright MCP.
- Establishing the MCP connection.
- Discovering MCP tools.
- Calling MCP tools.
- Cleaning up the connection.

---

# 13. Step 5 — Start Playwright MCP

```python
await mcp_manager.start()
```

Inside `start()`:

```text
tools.json
   |
   v
Read:
command = npx
args = @playwright/mcp@latest
   |
   v
Create StdioServerParameters
   |
   v
Start stdio client
   |
   v
Start @playwright/mcp
```

The resulting process relationship is:

```text
Python
  |
  | stdio
  v
@playwright/mcp
  |
  v
Playwright
  |
  v
Browser
```

---

# 14. Step 6 — MCP Initialization

The MCP manager creates a:

```python
ClientSession
```

and calls:

```python
await self.session.initialize()
```

This establishes the MCP session.

Conceptually:

```text
Python MCP Client
       |
       | initialize
       v
Playwright MCP
       |
       | ready
       v
Python MCP Client
```

The client should initialize the MCP session before using MCP operations.

---

# 15. Step 7 — Discover Tools

The manager calls:

```python
response = await self.session.list_tools()
```

This asks the actual Playwright MCP server:

> What tools do you provide?

The server responds with tool definitions.

Conceptually:

```text
Playwright MCP
 |
 +-- browser_navigate
 +-- browser_snapshot
 +-- browser_click
 +-- browser_type
 +-- ...
```

### Important

We do NOT manually write these tools into `tools.json`.

The MCP server is the source of truth for its tools.

---

# 16. Step 8 — Give Tools to Gemini

The MCP tool information contains things such as:

```text
Tool name
Description
Input schema
```

The Python application converts this information into Gemini-compatible function declarations.

Conceptually:

```text
MCP Tool
   |
   | name
   | description
   | input schema
   v
Gemini Function Declaration
```

For example:

```text
browser_navigate
-----------------

Description:
Navigate to a URL

Arguments:
url: string
```

Now Gemini knows:

> I have access to a browser navigation tool.

---

# 17. Step 9 — Create Gemini Chat

The code creates:

```python
chat = client.chats.create(
    model=model_name,
    config=chat_config
)
```

The configuration contains:

```text
System instruction
Temperature
Maximum output tokens
Top P
Tools
```

So Gemini now has:

```text
Conversation history
        +
Instructions
        +
Playwright tools
```

---

# 18. Step 10 — User Enters a Message

Example:

```text
You: Open google.com
```

The code sends the message to Gemini:

```python
response = chat.send_message(user_input)
```

Flow:

```text
User
 |
 v
Python
 |
 v
Gemini
```

---

# 19. Gemini Decides Whether a Tool Is Needed

Gemini may decide:

```text
"I need browser navigation."
```

Instead of returning normal text, Gemini returns a function/tool call.

Conceptually:

```json
{
  "name": "browser_navigate",
  "arguments": {
    "url": "https://google.com"
  }
}
```

The Python application receives this request.

---

# 20. Python Detects the Tool Call

The code checks:

```python
function_calls = response.function_calls
```

There are two possibilities.

### Case A — No tool call

```text
Gemini
 |
 v
Normal text
 |
 v
User
```

### Case B — Tool call

```text
Gemini
 |
 v
Function call
 |
 v
Python
```

---

# 21. Python Executes the MCP Tool

The code calls:

```python
result = await mcp_manager.call_tool(
    tool_name,
    tool_args
)
```

For example:

```text
tool_name:

browser_navigate
```

and:

```json
{
  "url": "https://google.com"
}
```

The flow becomes:

```text
Gemini
  |
  | browser_navigate(...)
  v
Python
  |
  v
MCPManager
  |
  v
MCP SDK
  |
  | MCP / stdio
  v
Playwright MCP
  |
  v
Playwright
  |
  v
Browser
```

---

# 22. Browser Executes the Action

Playwright performs the actual browser operation.

For navigation:

```text
Playwright
    |
    v
Chromium / Chrome
    |
    v
https://google.com
```

Important:

> Gemini does NOT directly control the browser.

Gemini only decides which tool should be used.

Python/MCP performs the tool execution.

---

# 23. Result Returns to Python

The browser result travels back:

```text
Browser
   |
   v
Playwright
   |
   v
Playwright MCP
   |
   v
MCP SDK
   |
   v
MCPManager
   |
   v
Python
```

---

# 24. Python Sends the Tool Result Back to Gemini

The application creates a function response:

```python
types.Part.from_function_response(...)
```

This tells Gemini:

> You asked me to execute this tool. Here is the result.

Then:

```python
response = chat.send_message(function_responses)
```

sends that result back to Gemini.

---

# 25. Gemini Can Call Another Tool

This is what makes it an **AI agent**.

For example:

```text
User:
Go to Google and search for OpenAI.
```

Gemini may perform:

```text
Gemini
 |
 +--> browser_navigate
 |        |
 |        v
 |     Browser
 |        |
 |        v
 |     Result
 |
 +--> browser_snapshot
 |        |
 |        v
 |     Browser
 |        |
 |        v
 |     Result
 |
 +--> browser_click
 |        |
 |        v
 |     Browser
 |        |
 |        v
 |     Result
 |
 +--> browser_snapshot
          |
          v
       Result
          |
          v
      Final answer
```

The agent loop continues until Gemini no longer requests a tool.

---

# 26. The Agent Loop

This is the most important flow:

```text
                 USER
                   |
                   v
                GEMINI
                   |
          +--------+--------+
          |                 |
       Tool call         Final answer
          |                 |
          v                 v
      MCPManager           USER
          |
          v
    Playwright MCP
          |
          v
       Browser
          |
          v
        Result
          |
          +----------------> GEMINI
                              |
                       Does it need
                       another tool?
                              |
                    +---------+---------+
                    |                   |
                   YES                  NO
                    |                   |
                    +-----> loop       Final answer
```

The fundamental agent pattern is:

```text
Think
  ↓
Tool
  ↓
Observe
  ↓
Think
  ↓
Tool
  ↓
Observe
  ↓
Answer
```

---

# 27. Example: "Open Google"

Suppose the user enters:

```text
You: Open google.com
```

### Step 1

Gemini receives:

```text
Open google.com
```

### Step 2

Gemini decides:

```text
I need browser navigation.
```

### Step 3

Gemini requests:

```text
browser_navigate(
    url="https://google.com"
)
```

### Step 4

Python receives the tool call.

### Step 5

Python calls:

```python
await mcp_manager.call_tool(
    "browser_navigate",
    {
        "url": "https://google.com"
    }
)
```

### Step 6

MCP sends the request to Playwright MCP.

### Step 7

Playwright navigates the browser.

### Step 8

The result comes back.

### Step 9

Python sends the result to Gemini.

### Step 10

Gemini produces:

```text
Google is now open.
```

---

# 28. Example: Multi-Step Agent Task

User:

```text
Go to Google, search for Playwright MCP,
open the official Playwright result and summarize it.
```

Gemini might dynamically perform:

```text
1. browser_navigate
        ↓
2. browser_snapshot
        ↓
3. browser_type
        ↓
4. browser_click
        ↓
5. browser_snapshot
        ↓
6. browser_click
        ↓
7. browser_snapshot
        ↓
8. Final answer
```

The Python program does NOT hard-code these steps.

Gemini decides the next tool based on the previous result.

That's what makes this an AI agent.

---

# 29. Roles of Each Component

| Component | Responsibility |
|---|---|
| User | Gives the task |
| Gemini | Reasons and decides whether/which tool to use |
| Python `main.py` | Runs the agent loop and orchestrates components |
| `MCPManager` | Manages MCP connection and tool calls |
| MCP Python SDK | Handles MCP protocol/transport details |
| Playwright MCP | Provides browser tools through MCP |
| Playwright | Performs browser automation |
| Browser | Executes the actual browser action |

---

# 30. Gemini Does NOT Directly Talk to Playwright

### Incorrect

```text
Gemini
  |
  v
Playwright
```

### Correct

```text
Gemini
  |
  v
Python Agent
  |
  v
MCPManager
  |
  v
MCP SDK
  |
  v
Playwright MCP
  |
  v
Playwright
  |
  v
Browser
```

The Python application is the orchestrator.

---

# 31. Gemini API Key vs MCP

These are separate connections.

### Gemini connection

```text
Python
  |
  | API key
  v
Gemini API
```

### MCP connection

```text
Python
  |
  | stdio / MCP
  v
Playwright MCP
```

Your Python program connects both worlds.

```text
                 Python Agent
                /             \
               v               v
          Gemini API       Playwright MCP
                                |
                                v
                            Playwright
                                |
                                v
                             Browser
```

---

# 32. Why Use MCP?

Without MCP, you would need custom integration code for every tool.

```text
Python
 |
 +-- custom Playwright integration
 +-- custom Search integration
 +-- custom GitHub integration
 +-- custom Database integration
```

With MCP:

```text
Python MCP Client
 |
 +-- Playwright MCP
 +-- Search MCP
 +-- GitHub MCP
 +-- Database MCP
```

MCP provides a standardized communication model between the client and tool servers.

---

# 33. Why Playwright MCP Instead of Playwright CLI?

### Playwright CLI

The LLM interacts with commands:

```text
LLM
 |
 v
playwright-cli command
 |
 v
Browser
```

For example:

```bash
playwright-cli open https://google.com
```

The CLI provides a command-line interface.

### Playwright MCP

The LLM interacts with structured tools:

```text
LLM
 |
 v
Tool call
 |
 v
MCP
 |
 v
Playwright
 |
 v
Browser
```

For example:

```text
browser_navigate(
    url="https://google.com"
)
```

Both can perform multi-step tasks.

The important difference is:

```text
CLI = command interface

MCP = standardized tool/protocol interface
```

MCP fits our AI agent architecture better because the agent can discover tools, select tools, execute them, receive results, and combine multiple tools in an agent loop.

---

# 34. Final Mental Model

Remember these five statements:

### 1. Gemini is the brain

```text
Gemini → decides what should happen
```

### 2. Python is the orchestrator

```text
Python → connects Gemini and tools
```

### 3. MCP is the protocol

```text
MCP → standard communication between client and server
```

### 4. Playwright MCP is the browser tool provider

```text
Playwright MCP → exposes browser capabilities as MCP tools
```

### 5. Playwright controls the browser

```text
Playwright → actually performs browser actions
```

So the complete mental model is:

```text
                    USER
                      |
                      v
                 Python Agent
                  /        \
                 /          \
                v            v
             Gemini       MCPManager
               |              |
               |              v
               |          MCP SDK
               |              |
               |            stdio
               |              |
               |              v
               |       Playwright MCP
               |              |
               |              v
               |          Playwright
               |              |
               |              v
               |           Browser
               |              |
               +<-------------+
                    Tool Result
```

---

# 35. One-Sentence Summary

> **Gemini decides what needs to be done, Python orchestrates the process, MCP provides the standardized communication layer, Playwright MCP provides browser tools, and Playwright performs the actual browser actions.**