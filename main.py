import asyncio
import random
import httpx
from decimal import Decimal
from datetime import datetime
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider
from openai import AsyncOpenAI

# 1. Setup the connection
client = AsyncOpenAI(
    base_url="http://11-cluster:8080/v1", 
    api_key="sk-local-dummy-key"           
)

model = OpenAIChatModel(
    "qwen3-30b", 
    provider=OpenAIProvider(openai_client=client)
)

# 2. Initialize the Agent
agent = Agent(
    model,
    system_prompt=(
        "You are a helpful AI assistant. ",
        "You have access to a real estate API to search for properties. ",
        "Use your tools whenever necessary.",
    )
)

# --- NEW: REGISTERING TOOLS ---

@agent.tool_plain
def get_current_time() -> str:
    """Returns the current date and local time. Use this when the user asks for the time."""
    now = datetime.now()
    return f"The current date and time is {now.strftime('%A, %B %d, %Y at %I:%M %p')}."

@agent.tool_plain
def roll_dice(sides: int) -> str:
    """Rolls a dice with the given number of sides. 
    
    Args:
        sides: The number of sides on the dice (e.g., 6 for a standard dice, 20 for D&D).
    """
    if sides < 2:
        return "Error: A dice must have at least 2 sides."
    
    result = random.randint(1, sides)
    return f"The dice rolled a {result}."

@agent.tool_plain
async def search_properties(
    title: str | None = None,
    published_before: str | None = None,
    published_after: str | None = None,
    price_under: float | None = None,
    price_over: float | None = None,
    flooring_under: float | None = None,
    flooring_over: float | None = None,
) -> str:
    """
    Search for properties based on filters. Use this tool when the user searches for apartments or properties.
    All arguments are optional.
    
    Args:
        title: The title of the property to search for.
        published_before: Filter by published date (ISO 8601 format, e.g., '2023-01-01T00:00:00').
        published_after: Filter by published date (ISO 8601 format).
        price_under: The maximum price.
        price_over: The minimum price.
        flooring_under: The maximum size in square meters.
        flooring_over: The minimum size in square meters.
    """
    payload = {}
    if title is not None: payload['title'] = title
    if published_before is not None: payload['published_before'] = published_before
    if published_after is not None: payload['published_after'] = published_after
    if price_under is not None: payload['price_under'] = price_under
    if price_over is not None: payload['price_over'] = price_over
    if flooring_under is not None: payload['flooring_under'] = flooring_under
    if flooring_over is not None: payload['flooring_over'] = flooring_over
    
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(
                "http://11-cluster:30800/query",
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=10.0
            )
            resp.raise_for_status()
            properties = resp.json()
            if not properties:
                return "No properties found matching the criteria."
            
            # Format properties nicely
            result_str = []
            for p in properties:
                title = p.get('title', 'N/A')
                price = p.get('price', 'N/A')
                size = p.get('flooring_m_squared', 'N/A')
                date = p.get('published_at', 'N/A')
                result_str.append(f"- {title} | Price: {price} | Size: {size} m² | Date: {date}")
                
            return f"Found {len(properties)} properties:\n" + "\n".join(result_str)
        except Exception as e:
            return f"Error fetching properties: {str(e)}"

# ------------------------------

async def main():
    print("🤖 Chat started! Type 'quit' or 'exit' to stop.\n")
    chat_history = []
    
    while True:
        user_input = input("You: ")
        
        if user_input.lower() in ['quit', 'exit']:
            print("Goodbye!")
            break
            
        print("\nQwen: ", end="", flush=True)
        
        # Run the stream exactly like before
        async with agent.run_stream(user_input, message_history=chat_history) as result:
            async for text in result.stream_text(delta=True):
                print(text, end="", flush=True)
                
            chat_history = result.all_messages()
            
        print("\n") 

if __name__ == "__main__":
    asyncio.run(main())