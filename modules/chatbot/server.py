from modules.chatbot.tools import mcp_chatbot
from core.logging import logger

def main():
    logger.info("Starting TrafficAI Chatbot MCP Server...")
    # FastMCP uses stdio by default when running run()
    mcp_chatbot.run()

if __name__ == "__main__":
    main()
