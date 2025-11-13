import os
import time
from agent import BrowserAgent
from llm_driver import get_next_action
from dotenv import load_dotenv

load_dotenv()

def run_workflow(task: dict):
    """
    Runs the full workflow for a single task.
    1. Sets up directories
    2. Initializes the agent
    3. Runs the See -> Think -> Act loop
    4. Cleans up
    """
    task_name = task.get("name")
    task_prompt = task.get("prompt")
    start_url = task.get("start_url")
    max_steps = task.get("max_steps", 10)

    print(f"\n🚀 Starting workflow for task: '{task_name}'")
    
    # 1. Setup output directory
    output_dir = os.path.join("dataset", task_name)
    os.makedirs(output_dir, exist_ok=True)
    
    # 2. Initialize Agent
    headless = os.getenv("HEADLESS", "False").lower() == "true"
    agent = BrowserAgent(headless=headless) # Set HEADLESS=True in .env for non-UI runs

    # Support two shapes for `start_url`: a plain string, or a dict with
    # {"url": "...", "login_check_selector": "..."} for headless login checks.
    login_selector = None
    if isinstance(start_url, dict):
        url = start_url.get("url") or start_url.get("start_url")
        login_selector = start_url.get("login_check_selector")
    else:
        url = start_url

    agent.navigate(url)

    # Give the page a moment to settle
    time.sleep(2)

    # If not headless, prefer an interactive login flow so the user can log in.
    if not headless:
        confirmed = agent.wait_for_login(selector=login_selector)
        if not confirmed:
            # Fallback: ask the user to confirm interactively
            print("⚠️ Login was not detected automatically. If you're not logged in, please log in in the browser and press Enter here to continue.")
            try:
                input("Press Enter to continue after logging in: ")
            except Exception:
                print("⚠️ Unable to read interactive input; continuing anyway.")
    else:
        # Headless: we rely on login_selector if provided; otherwise continue.
        if login_selector:
            ok = agent.wait_for_login(selector=login_selector)
            if not ok:
                print("⚠️ Headless login check selector did not appear; continuing anyway.")

    # 3. Main Loop
    seen_clickables = set()
    for i in range(max_steps):
        # If exploration is enabled, perform an exploration action before
        # taking the next screenshot so consecutive screenshots differ.
        if i > 0 and isinstance(task, dict) and task.get("explore"):
            strategy = task.get("explore_strategy", "auto_scroll")
            if strategy == "auto_scroll":
                print(f"🔍 Exploring: auto-scrolling before step {i+1}...")
                agent.auto_scroll_step()
                # give the page a moment to repaint after scrolling
                time.sleep(1)
            elif strategy == "click_links":
                print(f"🔍 Exploring: clicking first unseen interactive element before step {i+1}...")
                clicked = agent.click_first_unseen(seen_clickables)
                if clicked:
                    print(f"✅ Clicked: '{clicked}'")
                    seen_clickables.add(clicked)
                    time.sleep(1)
                else:
                    print("⚠️ No unseen clickable found — falling back to auto-scroll.")
                    agent.auto_scroll_step()
                    time.sleep(1)

        step_path = os.path.join(output_dir, f"step_{i+1}.png")
        agent.capture_screenshot(step_path)

        dom_summary = agent.get_simplified_dom()

        # Guard against empty DOM
        if not dom_summary:
            print("⚠️ DOM summary is empty, waiting and retrying...")
            time.sleep(2)
            dom_summary = agent.get_simplified_dom()

        print(f"Step {i+1}: Current DOM\n-----\n{dom_summary}\n-----")

        # If the task is in screenshot mode, skip LLM and just collect data.
        if isinstance(task, dict) and task.get("mode") == "screenshot":
            continue

        # Otherwise use the LLM to decide the next action
        action = get_next_action(task_prompt, dom_summary)

        if not action or action.get("action") == "finish":
            print("✅ Task finished.")
            break

        if action.get("action") == "error":
            print("❌ Agent encountered an error. Stopping workflow.")
            break

        agent.execute_action(action)
        time.sleep(2) # Wait for UI to update after action

    # 4. Final state screenshot and cleanup
    agent.capture_screenshot(os.path.join(output_dir, "final_state.png"))
    agent.close()
    print(f"🏁 Workflow for '{task_name}' complete. Check the '{output_dir}' folder.")


if __name__ == "__main__":
    # === DEFINE YOUR TASKS HERE ===
    
    # You will need to be logged into Linear/Notion for these to work.
    # The agent will start from the URL you provide.
    
    # For this run we focus on the Notion example you provided. Replace or
    # expand this list to run other tasks.
    # For this run we focus on the Notion page you provided. We're using
    # mode="screenshot" so the agent will only capture screenshots and DOM
    # summaries and will NOT call the LLM (avoids needing an API key).
    tasks = [
        {
            "name": "notion_capture_page",
            "prompt": "Capture screenshots and DOM summaries for the provided Notion page (no page creation).",
            # Start URL set to the Notion page you provided
            "start_url": "https://www.notion.so/Agentic-AI-Project-Hub-2a63bb0b3a7480ffa118ca1138ea8e5b",
            "mode": "screenshot",
            # How many screenshots to take while exploring the page
            "max_steps": 5,
            # Enable exploration and prefer clicking interactive elements first
            "explore": True,
            "explore_strategy": "click_links"
        }
    ]
    
    # Run all defined tasks
    for task in tasks:
        run_workflow(task)