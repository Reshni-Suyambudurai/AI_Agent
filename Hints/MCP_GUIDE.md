# MCP Integration Guide

## Overview
The chatbot now supports **Model Context Protocol (MCP)** integration, allowing Gemini to use external tools and data sources for enhanced responses.

## Flow Architecture

```
User Input
    ↓
Chatbot (loads MCPs from mcps.json)
    ↓
Sends user message + available tool definitions to Gemini
    ↓
Gemini reasons about whether it needs a tool
    ↓
    IF tool needed:
    - Gemini returns: TOOL REQUEST {tool_name, parameters}
    ↓
    Chatbot extracts tool call
    ↓
    MCP Manager routes to appropriate MCP server
    ↓
    MCP Server executes tool (e.g., web search, file read)
    ↓
    Result returned to Chatbot
    ↓
    Result sent back to Gemini
    ↓
    Gemini generates natural-language answer using tool result
    ↓
Response to User
```

## Files

### 1. **mcps.json** - MCP Configuration
Defines all available MCP servers and their tools.

```json
{
  "mcps": [
    {
      "name": "web-search",
      "type": "sse",
      "url": "http://localhost:3000",
      "description": "Search the web for current information",
      "enabled": false,  // ← Set to true to enable this MCP
      "tools": [
        {
          "name": "search_web",
          "description": "Search the web for information on any topic",
          "inputSchema": {
            "type": "object",
            "properties": {
              "query": {
                "type": "string",
                "description": "The search query"
              }
            },
            "required": ["query"]
          }
        }
      ]
    }
  ]
}
```

**Key Fields:**
- `enabled`: Set to `true` to activate an MCP
- `url`: Where the MCP server is running
- `tools`: List of available functions in that MCP

### 2. **mcp_manager.py** - MCP Client Manager
Handles MCP connections and tool execution.

**Key Methods:**
- `load_config()` - Loads mcps.json
- `get_tool_definitions()` - Returns tools in Gemini format
- `process_tool_call(tool_name, tool_input)` - Executes a tool
- `has_tools()` - Checks if any MCPs are enabled

### 3. **chatbot.py** - Enhanced with MCP Support
Now includes:
- MCP Manager initialization
- Tool definitions sent to Gemini
- Tool call detection and execution
- Result feedback to Gemini

## How to Use

### Step 1: Enable an MCP
Edit `mcps.json` and set `enabled: true` for the MCP you want to use:

```json
{
  "name": "web-search",
  "enabled": true,  // Changed from false
  ...
}
```

### Step 2: Start the MCP Server
Before running the chatbot, the MCP server must be running:

```bash
# Example: Start web-search MCP on localhost:3000
python -m web_search_mcp --port 3000
```

### Step 3: Run the Chatbot
```bash
python chatbot.py
```

Startup output will show:
```
✓ Loaded 1 MCP(s)
✓ Available tools: ['search_web']
```

### Step 4: Use the Tool
Ask the chatbot something that requires a tool:

```
You: What's the latest news about AI?

Bot: I'll search for the latest AI news for you.

[Calling tool: search_web]
[Tool result received]

[Generates response using search results]
```

## Example MCPs

### Web Search MCP
```json
{
  "name": "web-search",
  "url": "http://localhost:3000",
  "tools": [
    {
      "name": "search_web",
      "description": "Search the web for information"
    }
  ]
}
```

### Filesystem MCP
```json
{
  "name": "filesystem",
  "url": "http://localhost:3001",
  "tools": [
    {
      "name": "read_file",
      "description": "Read file contents"
    },
    {
      "name": "write_file",
      "description": "Write to a file"
    }
  ]
}
```

### Code Execution MCP
```json
{
  "name": "code-execution",
  "url": "http://localhost:3002",
  "tools": [
    {
      "name": "execute_python",
      "description": "Execute Python code safely"
    }
  ]
}
```

## How Gemini Decides to Use Tools

Gemini will use a tool when:
1. The user asks for current/external data (news, weather, web info)
2. File operations are needed (read, write, analyze files)
3. Code execution is required
4. Complex calculations or data processing is needed

**Example Prompts That Trigger Tools:**
- "What's the latest AI research?"
- "Read the file data.csv and summarize it"
- "Execute this Python code: ..."
- "What's the weather in New York?"

## Troubleshooting

### No tools available
```
ℹ No MCPs enabled. Enable MCPs in mcps.json to extend chatbot capabilities.
```
**Solution:** Set `enabled: true` in mcps.json

### Connection error
```
[Tool error: Failed to connect to MCP server]
```
**Solution:** Make sure the MCP server is running at the configured URL

### Tool not found
```
[Tool error: Tool 'search_web' not found in any enabled MCP]
```
**Solution:** Check tool name matches mcps.json configuration

## Adding New MCPs

1. Create an MCP server that listens on a port
2. Add entry to `mcps.json` with server details and tools
3. Set `enabled: true`
4. Restart chatbot

## Best Practices

✓ Only enable MCPs you're actually using
✓ Keep MCP servers running before starting chatbot
✓ Test tool connections independently
✓ Use descriptive tool descriptions
✓ Provide complete inputSchema definitions
✓ Add appropriate error handling in MCP servers
