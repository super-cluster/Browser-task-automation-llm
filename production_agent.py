import os
import json
import logging
from playwright.async_api import async_playwright, Page, BrowserContext
from openai import AsyncOpenAI
from dotenv import load_dotenv
from interactive_extractor import InteractiveExtractor

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

# Configuration
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://ollama.com/v1")
OPENAI_BASE_URL_LOCAL = os.getenv("OPENAI_BASE_URL_LOCAL", "http://localhost:11434")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise ValueError("OPENAI_API_KEY environment variable is required")
MODEL_NAME = "gpt-oss:120b"  # User's preferred model
MODEL_NAME_LOCAL = "llama3.2"  # User's preferred model

client = AsyncOpenAI(base_url=OPENAI_BASE_URL, api_key=OPENAI_API_KEY)

class BrowserAgent:
    def __init__(self, task: str):
        self.task = task
        self.history = []
        self.max_steps = 30
        self.extractor = InteractiveExtractor()
        self.current_elements = []  # Store current page elements

    async def start(self):
        logger.info(f"Starting agent with task: {self.task}")
        async with async_playwright() as p:
            # Launch with enhanced anti-detect args
            context = await p.chromium.launch_persistent_context(
                user_data_dir="./agent_user_data",
                headless=False,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-infobars",
                    "--disable-dev-shm-usage",
                    "--disable-accelerated-2d-canvas",
                    "--no-first-run",
                    "--no-zygote",
                    "--disable-gpu",
                ],
                user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
                viewport={"width": 1920, "height": 1080},
                locale="en-US",
                timezone_id="America/New_York"
            )
            
            page = context.pages[0] if context.pages else await context.new_page()
            
            # Allow geolocation or other permissions if needed
            await context.grant_permissions(['geolocation'], origin='https://www.google.com')

            await self.run_loop(page)
            
            # Keep browser open for a moment if needed, or close
            # await context.close()

    async def run_loop(self, page: Page):
        # Initial navigation to Google if not handled by LLM
        # But let's start blank and see what LLM does
        # await page.goto("https://www.google.com")
        
        for step in range(1, self.max_steps + 1):
            logger.info(f"--- Step {step} ---")
            
            # 1. Observe
            observation = await self.observe(page)
            
            # 2. Reason (Ask LLM)
            action_plan = await self.reason(observation)
            
            # 3. Act
            result = await self.execute(page, action_plan)
            
            # 4. Update History
            self.history.append({
                "step": step,
                "observation": "<omitted_large_content>", # simplified for history
                "action": action_plan,
                "result": result
            })
            
            if result.get("status") == "DONE":
                logger.info("Task completed successfully!")
                break
                
            # Short wait for stability
            await page.wait_for_timeout(2000)

    async def observe(self, page: Page) -> str:
        url = page.url
        title = await page.title()
        
        # Extract interactive elements if __name__ == "__main__":
#     task = "Search Google for 'latest Playwright python version' and tell me the version number from the results."
#     agent = BrowserAgent(task)
#     asyncio.run(agent.start())(returns dict for O(1) lookup)
        self.current_elements = await self.extractor.extract(page)
        
        # Get natural language representation for LLM
        elements_description = await self.extractor.to_natural_language(self.current_elements)
        
        observation_text = f"""
        URL: {url}
        Page Title: {title}
        
        INTERACTIVE ELEMENTS:
        {elements_description}
        
        Note: Each element has a unique ID (e.g., elem_abc123) that you can use to click it.
        """
        return observation_text

    async def reason(self, observation: str) -> dict:
        system_prompt = """
        You are an advanced autonomous browser agent. Your goal is to complete the user's task on the web.
        You can navigate, click, type, scroll, and read.
        
        RESPONSE FORMAT:
        You must respond with a SINGLE JSON object representing your next action.
        
        AVAILABLE ACTIONS:
        1. {"action": "goto", "url": "https://example.com"}
           - Navigate to a URL.
        
        2. {"action": "click_id", "element_id": "elem_abc123"}
           - Click an element by its unique ID (PREFERRED METHOD).
           - Example: {"action": "click_id", "element_id": "elem_a1b2c3d4"}
        
        3. {"action": "click", "label": "Exact Text Label"}
           - Click a link or button by text label (fallback if ID not available).
        
        4. {"action": "type_id", "element_id": "elem_abc123", "text": "search query"}
           - Type text into an input field by its ID (PREFERRED).
        
        5. {"action": "type", "label": "Input Label", "text": "search query"}
           - Type text into an input field by label (fallback).
        
        6. {"action": "submit"}
            - Press Enter to submit a form.
            
        7. {"action": "scroll", "direction": "down"}
           - Scroll "down" or "up" to see more results.
           
        8. {"action": "extract_content"}
           - Read the full text of the current page.
           
        9. {"action": "done", "summary": "I have extracted the information..."}
           - Task complete.
           
        RULES:
        - ALWAYS prefer click_id and type_id over click and type for reliability.
        - Use the element IDs from the INTERACTIVE ELEMENTS list.
        - If you need to search on Google, go to google.com first.
        - Respond ONLY with JSON.
        """
        
        user_msg = f"""
        TASK: {self.task}
        
        HISTORY:
        {json.dumps(self.history, indent=2)}
        
        CURRENT OBSERVATION:
        {observation}
        
        What is your next action?
        """
        
        try:
            response = await client.chat.completions.create(
                model=MODEL_NAME,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_msg}
                ],
                response_format={"type": "json_object"},
                temperature=0.2
            )
            content = response.choices[0].message.content
            logger.info(f"LLM Response: {content}")
            return json.loads(content)
        except Exception as e:
            logger.error(f"LLM Error: {e}")
            # Fallback or retry logic could go here
            return {"action": "wait", "reason": "LLM failed"}

    async def execute(self, page: Page, action: dict) -> dict:
        logger.info(f"Executing Action: {action}")
        try:
            act = action.get("action")
            
            if act == "goto":
                await page.goto(action["url"])
                return {"status": "success", "msg": f"Navigated to {action['url']}"}
            
            elif act == "click_id":
                element_id = action.get("element_id")
                # Find element by ID (O(1) lookup)
                elem = self.current_elements.get(element_id)
                if not elem:
                    return {"status": "error", "msg": f"Element {element_id} not found"}
                
                # Click using CSS selector
                try:
                    await page.locator(elem.selector).first.click(timeout=3000)
                    return {"status": "success", "msg": f"Clicked element {element_id} ({elem.label})"}
                except Exception as e:
                    # Fallback to XPath
                    try:
                        await page.locator(f"xpath={elem.xpath}").first.click(timeout=3000)
                        return {"status": "success", "msg": f"Clicked element {element_id} via XPath"}
                    except:
                        return {"status": "error", "msg": f"Failed to click {element_id}: {str(e)}"}
            
            elif act == "click":
                label = action.get("label")
                # Try strict match first
                try:
                    await page.get_by_text(label, exact=True).first.click(timeout=2000)
                except:
                    try:
                        # Try role-based
                        await page.get_by_role("link", name=label).first.click(timeout=2000)
                    except:
                        try:
                            await page.get_by_role("button", name=label).first.click(timeout=2000)
                        except:
                            # Loose match
                            await page.get_by_text(label).first.click(timeout=3000)
                            
                return {"status": "success", "msg": f"Clicked {label}"}
            
            elif act == "type_id":
                element_id = action.get("element_id")
                text = action.get("text")
                # Find element by ID (O(1) lookup)
                elem = self.current_elements.get(element_id)
                if not elem:
                    return {"status": "error", "msg": f"Element {element_id} not found"}
                
                # Type using CSS selector
                try:
                    await page.locator(elem.selector).first.fill(text)
                    return {"status": "success", "msg": f"Typed '{text}' into {element_id}"}
                except Exception as e:
                    return {"status": "error", "msg": f"Failed to type into {element_id}: {str(e)}"}
                
            elif act == "type":
                label = action.get("label")
                text = action.get("text")
                try:
                    # Try aria label
                    await page.get_by_label(label).fill(text)
                except:
                    # Try placeholder
                    await page.get_by_placeholder(label).fill(text)
                return {"status": "success", "msg": f"Typed '{text}' into {label}"}
                
            elif act == "submit":
                 await page.keyboard.press("Enter")
                 return {"status": "success", "msg": "Pressed Enter"}
            
            elif act == "scroll":
                direction = action.get("direction", "down")
                scroll_amount = action.get("amount", 500)  # Configurable scroll distance
                
                # Use JavaScript for smooth scrolling
                if direction == "down":
                    await page.evaluate(f"window.scrollBy({{ top: {scroll_amount}, behavior: 'smooth' }})")
                else:
                    await page.evaluate(f"window.scrollBy({{ top: -{scroll_amount}, behavior: 'smooth' }})")
                
                # Wait for smooth scroll animation to complete
                await page.wait_for_timeout(800)
                return {"status": "success", "msg": f"Smoothly scrolled {direction}"}
                
            elif act == "extract_content":
                text = await DomExtractor.get_visible_text(page)
                logger.info(f"Extracted Content: {text[:500]}...")
                return {"status": "success", "content": text[:2000]} # Limit return size
                
            elif act == "done":
                return {"status": "DONE", "summary": action.get("summary")}
                
            return {"status": "error", "msg": "Unknown Action"}
            
        except Exception as e:
            logger.error(f"Execution Error: {e}")
            return {"status": "error", "msg": str(e)}

# 
