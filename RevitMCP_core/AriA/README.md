# AriA - Assistant pour Revit IA

AI-powered assistant integrated directly into Autodesk Revit.

## Features

- 🤖 **Natural Language Commands** - Describe what you want in plain language
- 🎤 **Voice Input** - Speak your commands instead of typing
- 🏗️ **Model Creation** - Create walls, doors, windows, rooms with AI
- 📐 **Documentation** - Generate sheets, schedules, dimensions
- 🔄 **Real-time Streaming** - See AI responses as they're generated
- 🎯 **Selection Awareness** - AI knows what you have selected
- 🌐 **Multi-language** - French, English, Spanish, German

## Requirements

- Revit 2026
- .NET Framework 4.8
- Windows Speech Recognition (for voice input)
- OpenClaw Gateway running (local or remote)
- RevitMCP Server running

## Voice Input

AriA includes voice input powered by Windows Speech Recognition:

1. Click the 🎤 microphone button
2. Speak your command
3. Text appears in the input box
4. Message auto-sends after a brief pause

**Voice Commands Examples:**
- "Create a wall from zero zero to fifty zero"
- "Add door on this wall"
- "Show me all rooms"
- "Delete selected elements"

**Note:** Voice input requires Windows Speech Recognition to be set up in Windows Settings.

## Installation

1. Download the latest release
2. Copy `AriA.dll` and `AriA.addin` to:
   ```
   %APPDATA%\Autodesk\Revit\Addins\[Version]\
   ```
3. Restart Revit
4. Look for the "AriA" tab in the ribbon

## Configuration

Click the ⚙ button in the AriA panel to open settings:

| Setting | Description | Default |
|---------|-------------|---------|
| Gateway URL | OpenClaw gateway WebSocket URL | ws://localhost:18789 |
| RevitMCP URL | RevitMCP server HTTP URL | http://localhost:8001 |
| Session ID | Unique session identifier | aria-revit |
| Language | AI response language | en |
| Auto-connect | Connect on Revit startup | true |
| Show tool calls | Display tool execution in chat | true |
| Selection awareness | Send selection context to AI | true |

## Usage

### Basic Commands

```
Create a 2000 sq ft house with 3 bedrooms
```

```
Add windows to the exterior walls
```

```
Create a sheet for the first floor plan
```

```
List all rooms in the model
```

### Selection-Aware Commands

Select elements in Revit, then:

```
What am I looking at?
```

```
Delete the selected walls
```

```
Change these doors to a different type
```

## Architecture

```
┌─────────────────────────────────────────────────┐
│                   Revit                          │
│  ┌───────────────┐     ┌────────────────────┐  │
│  │  AriA Panel   │     │   RevitMCP         │  │
│  │  (WPF/WS)     │     │   Server :8001     │  │
│  └───────┬───────┘     └────────────────────┘  │
│          │                       ▲              │
└──────────┼───────────────────────┼──────────────┘
           │ WebSocket             │ HTTP
           ▼                       │
    ┌──────────────────┐           │
    │  OpenClaw        │───────────┘
    │  Gateway :18789  │    AI calls tools
    │                  │
    │  Routes chat     │
    │  Runs AI model   │
    └──────────────────┘
```

## Development

### Build

```bash
# Open in Visual Studio 2019+
# Build in Release mode
# Output: AriA.dll
```

### Project Structure

```
AriA/
├── AriAApp.cs           # Entry point
├── AriA.csproj          # Project file
├── AriA.addin           # Revit manifest
├── Panels/
│   ├── ChatPanel.xaml   # Chat UI
│   └── ChatPanel.xaml.cs
├── WebSocket/
│   └── GatewayClient.cs # WebSocket client
├── Settings/
│   ├── Settings.cs
│   └── SettingsWindow.xaml
└── Resources/
    └── Icons/
```

### Dependencies

- RevitAPI.dll
- RevitAPIUI.dll
- Newtonsoft.Json
- System.Net.WebSockets

## Roadmap

- [x] Basic chat panel
- [x] WebSocket connection
- [x] Settings UI
- [ ] Voice input
- [ ] Custom quick actions
- [ ] Template library
- [ ] Multi-model support
- [ ] Collaboration features

## License

TBD

## Support

- GitHub Issues: [repo url]
- Email: support@aria-revit.com

---

*AriA - Making Revit smarter, one command at a time.*
