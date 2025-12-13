# -*- coding: utf-8 -*-
from mcp.server.fastmcp import FastMCP
import httpx
from tools import register_tools
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Define the server
mcp = FastMCP("RevitMCP")

# CONFIGURATION
REVIT_PORT = 48884
BASE_URL = "http://localhost:{}/revit_mcp".format(REVIT_PORT)

logger.info(f"Connecting to Revit on Port {REVIT_PORT}...")

# --- Helper Functions ---

async def revit_get(endpoint, ctx=None):
    url = f"{BASE_URL}{endpoint}"
    logger.info(f"GET {url}")
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.get(url, timeout=60.0)
            try: return resp.json()
            except: return {"error": resp.text, "status": resp.status_code}
        except httpx.ConnectError:
            return {"error": f"Connection Refused on port {REVIT_PORT}. Is Revit running?"}
        except Exception as e:
            return {"error": str(e)}

async def revit_post(endpoint, data, ctx=None):
    url = f"{BASE_URL}{endpoint}"
    logger.info(f"POST {url}")
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(url, json=data, timeout=60.0)
            try: return resp.json()
            except: return {"error": resp.text, "status": resp.status_code}
        except httpx.ConnectError:
            return {"error": f"Connection Refused on port {REVIT_PORT}. Is Revit running?"}
        except Exception as e:
            return {"error": str(e)}

# --- REGISTRATION STRATEGY ---
# Load ALL tools at startup.
# We pass 'None' for revit_image_func as we aren't using image features yet.
register_tools(mcp, revit_get, revit_post, None)

if __name__ == "__main__":
    print(f"\nRevit MCP Server Running for Port {REVIT_PORT}")
    print("   Mode: Full Toolset Loaded (Lite Descriptions)")
    print("   Press Ctrl+C to stop\n")
    mcp.run()