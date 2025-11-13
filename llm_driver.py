import os
import json
import re  # We need this to extract the JSON
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# This is the key change. We point the OpenAI client to Hugging Face's
# OpenAI-compatible API router.
# Prefer Hugging Face's new OpenAI-compatible router endpoint if HF_TOKEN is provided.
# Fallback to default OpenAI behavior if OPENAI_API_KEY is set instead.
hf_token = os.getenv("HF_TOKEN")
openai_key = os.getenv("OPENAI_API_KEY")

# Decide which provider to use. Prefer OpenAI if an OpenAI key is present.
provider = None
model = os.getenv("LLM_MODEL")

if openai_key:
    provider = "openai"
    client = OpenAI(api_key=openai_key)
    # default model for OpenAI
    if not model:
        model = "gpt-3.5-turbo"
elif hf_token:
    provider = "huggingface"
    client = OpenAI(
        base_url="https://router.huggingface.co/hf-inference",
        api_key=hf_token
    )
    # default model for Hugging Face inference router
    if not model:
        model = "mistralai/Mistral-7B-Instruct-v0.2"
else:
    # No API key configured; create a client without keys so errors are surfaced clearly.
    client = OpenAI()
    if not model:
        model = "gpt-3.5-turbo"

def get_next_action(task: str, dom_summary: str) -> dict:
    """
    This is the core "Brain" of the agent.
    It uses an LLM to decide the next action based on the task and the current UI.
    """
    
    system_prompt = """
    You are an expert web automation assistant. Your goal is to guide a script to complete a task.
    Based on the user's high-level task and the simplified DOM of the current webpage, you must determine the single next action to take.
    
    The simplified DOM is a list of interactive elements like this:
    <button name='Create Project'>
    <a name='Settings'>
    <input name='Project Name'>
    
    Return ONLY a JSON object with one of three formats:
    1. To click an element: `{"action": "click", "target": "<name of element>"}`
    2. To type into an input field: `{"action": "type", "target": "<label of input>", "text": "Example Text"}`
    3. When the task is complete: `{"action": "finish"}`

    Be precise. The `target` must exactly match the `name` from the simplified DOM.
    Think step-by-step and only return the very next action.
    """
    
    user_prompt = f"Task: {task}\n\nCurrent Simplified DOM:\n{dom_summary}"

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.01, # Low temperature for consistent, predictable output
            max_tokens=250,
        )
        
        raw_response = response.choices[0].message.content
        print(f"🧠 LLM Raw Response: {raw_response}")

        # Extract the JSON block from the response
        # Open source models sometimes add text like "Here is the JSON:"
        json_match = re.search(r'\{.*\}', raw_response, re.DOTALL)
        
        if json_match:
            action_json = json_match.group(0)
            return json.loads(action_json)
        else:
            print("❌ LLM Error: No JSON object found in the response.")
            return {"action": "error", "details": "No JSON found"}

    except Exception as e:
        print(f"❌ LLM Error: {e}")
        return {"action": "error", "details": str(e)}