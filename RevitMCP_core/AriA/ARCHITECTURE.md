# AriA - Assistant pour Revit IA

WebSocket-based AI assistant integrated into Autodesk Revit.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Revit (Windows)                       │
│                                                          │
│  ┌──────────────┐     ┌──────────────────────────────┐  │
│  │   AriA       │     │        RevitMCP              │  │
│  │   Panel      │     │        Server                │  │
│  │   (WPF)      │     │        :8001                 │  │
│  │              │     │                              │  │
│  │  ┌────────┐  │     │  Tools:                      │  │
│  │  │ Chat   │  │     │  - create_wall               │  │
│  │  │ UI     │  │     │  - place_door                │  │
│  │  │        │  │     │  - list_levels               │  │
│  │  │        │  │     │  - export_pdf                │  │
│  │  └────────┘  │     │  - ... 294 tools             │  │
│  │       │      │     └──────────────────────────────┘  │
│  │       │ WebSocket            ▲                       │
│  │       │                      │ HTTP                  │
│  └───────┼──────────────────────┼───────────────────────┘
│          │                      │
└──────────┼──────────────────────┼───────────────────────┘
           │                      │
           ▼                      │
    ┌──────────────────┐          │
    │  OpenClaw        │          │
    │  Gateway         │◄─────────┘
    │  :18789          │    AI calls tools
    │                  │
    │  - Routes chat   │
    │  - Runs AI model │
    │  - Streams       │
    │    responses     │
    └──────────────────┘
```

## Connection Modes

### Mode 1: Local (Recommended for production)
OpenClaw runs on same machine as Revit:
```
AriA Panel --> ws://localhost:18789 --> OpenClaw --> http://localhost:8001 --> RevitMCP
```

**Pros:** No network dependency, fastest response
**Cons:** Requires OpenClaw installation on user machine

### Mode 2: Remote (SaaS / Team)
OpenClaw runs on server, users connect over tailnet/internet:
```
AriA Panel --> ws://server:18789 --> OpenClaw --> http://user-tailnet-ip:8001 --> RevitMCP
```

**Pros:** Centralized AI, team sharing
**Cons:** Network latency, requires connectivity

### Mode 3: Hybrid (Agent per seat)
Each user gets their own OpenClaw agent (Claw Pen style):
```
AriA Panel --> ws://localhost:18790 --> Agent --> http://localhost:8001 --> RevitMCP
```

**Pros:** Isolated per user, customizable
**Cons:** Resource overhead per user

## Components

### 1. AriA Panel (Revit Add-in)

**Files:**
```
AriA/
├── AriA.csproj              # Revit add-in project
├── AriAApp.cs               # IExternalApplication entry
├── Panels/
│   ├── ChatPanel.xaml       # WPF chat UI
│   ├── ChatPanel.xaml.cs    # Code-behind
│   └── ChatViewModel.cs     # MVVM binding
├── WebSocket/
│   ├── WebSocketClient.cs   # Connection management
│   └── MessageProtocol.cs   # OpenClaw protocol
├── Models/
│   ├── ChatMessage.cs       # Message model
│   └── ServerConfig.cs      # Connection settings
└── Resources/
    └── Icons/               # Panel icons
```

### 2. WebSocket Protocol

OpenClaw gateway uses this protocol:

```json
// Client -> Server (Send message)
{
  "type": "chat",
  "content": "Create a 50x40 house",
  "session_id": "aria-main"
}

// Server -> Client (Stream start)
{
  "type": "stream_start",
  "message_id": "abc123"
}

// Server -> Client (Stream chunk)
{
  "type": "stream_chunk",
  "message_id": "abc123",
  "content": "Creating walls..."
}

// Server -> Client (Stream end)
{
  "type": "stream_end",
  "message_id": "abc123"
}

// Server -> Client (Tool call)
{
  "type": "tool_call",
  "tool": "create_walls_batch",
  "status": "running"
}

// Server -> Client (Tool result)
{
  "type": "tool_result",
  "tool": "create_walls_batch",
  "status": "success",
  "result": {...}
}
```

### 3. Chat UI Features

**Essential:**
- Message input (textbox + send button)
- Message history (scrollable)
- Streaming text display
- Connection status indicator

**Nice to have:**
- Typing indicator during AI response
- Tool call progress display
- Quick action buttons (common tasks)
- Model selection dropdown
- Settings panel (server URL, etc.)

## Implementation Plan

### Phase 1: Core Panel (Week 1)
- [ ] Create Revit add-in project
- [ ] Dockable WPF panel
- [ ] WebSocket client
- [ ] Basic chat UI
- [ ] Connect to OpenClaw gateway

### Phase 2: Polish (Week 2)
- [ ] Streaming display
- [ ] Tool call visualization
- [ ] Error handling
- [ ] Connection management
- [ ] Settings UI

### Phase 3: Integration (Week 3)
- [ ] Revit selection awareness (AI knows what's selected)
- [ ] Quick actions (context menus)
- [ ] Voice input (optional)
- [ ] Multi-language support

### Phase 4: Packaging (Week 4)
- [ ] Installer (.exe or Revit add-in store)
- [ ] License management
- [ ] Documentation
- [ ] Demo videos

## Configuration

```json
// aria-config.json
{
  "gateway_url": "ws://localhost:18789",
  "revit_mcp_url": "http://localhost:8001",
  "session_id": "aria-revit",
  "model": "default",
  "language": "fr",
  "features": {
    "streaming": true,
    "tool_progress": true,
    "selection_awareness": true
  }
}
```

## Dependencies

**NuGet Packages:**
- `WebSocketSharp` or `System.Net.WebSockets`
- `Newtonsoft.Json`
- `RevitAPI` (Revit SDK)
- `RevitAPIUI` (Revit UI SDK)

**External:**
- OpenClaw Gateway (running on :18789)
- RevitMCP Server (running on :8001)

## Market Positioning

**For:**
- Architectural firms using Revit
- BIM managers
- Drafters wanting AI assistance
- Teams wanting to automate repetitive tasks

**Value Prop:**
- Design buildings with natural language
- Automate documentation
- Reduce drafting time
- No context switching (chat inside Revit)

**Competitors:**
- CoPilot for Revit (Microsoft)
- Autodesk AI features
- Various plugins

**Differentiation:**
- Full control (self-hosted option)
- French-first (Assistant *pour* Revit)
- 294+ tools, deep integration
- Open architecture (skill system)

## Pricing Ideas

| Tier | Features | Price |
|------|----------|-------|
| Solo | Single user, local | $29/mo |
| Team | 5 users, shared server | $99/mo |
| Enterprise | Unlimited, on-premise | Custom |

---

## Next Steps

1. Create GitHub repo: `github.com/yourorg/aria-revit`
2. Set up Revit add-in project structure
3. Implement WebSocket client
4. Build basic chat UI
5. Test with OpenClaw gateway

Want me to start writing the C# code for the panel?
