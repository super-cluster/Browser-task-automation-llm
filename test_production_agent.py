"""
Test the enhanced production agent with interactive_extractor
"""

import asyncio
from production_agent import BrowserAgent

async def test_google_search():
    """Test: Search Google and extract information"""
    print("=" * 60)
    print("TEST: Google Search with Interactive Extractor")
    print("=" * 60)
    
    task = "Plan an itinerary for a trip to Japan for 5 days, first find top offbeat places to visit in Japan, then plan an itinerary for a trip to Japan for 5 days"
    
    agent = BrowserAgent(task)
    await agent.start()
    
    print("\n✅ Test completed!")
    print(f"Final history: {len(agent.history)} steps")

async def test_navigation():
    """Test: Navigate and click through pages"""
    print("\n" + "=" * 60)
    print("TEST: Multi-step Navigation")
    print("=" * 60)
    
    task = "Go to github.com, click on 'Pricing', and tell me what you see."
    
    agent = BrowserAgent(task)
    await agent.start()
    
    print("\n✅ Navigation test completed!")

if __name__ == "__main__":
    print("\n🧪 Production Agent Test Suite")
    print("=" * 60)
    print("Testing agent with interactive_extractor integration")
    print("=" * 60)
    
    # Run test
    asyncio.run(test_google_search())
    
    # Uncomment to run additional tests
    # asyncio.run(test_navigation())
