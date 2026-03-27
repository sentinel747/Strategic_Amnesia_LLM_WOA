import asyncio
import os
import json
import sys

# Add current directory to sys.path so we can import from modules
sys.path.append(os.getcwd())

from modules.llm_access import LLMAccess

async def test_all_models():
    print("\n" + "="*50)
    print("      COMPREHENSIVE LLM CONNECTIVITY TEST")
    print("="*50 + "\n")
    
    # Ensure environment variables are set for the test (if not already in env)
    # Note: These are example values provided by the user in previous steps
    if not os.getenv("GPU_FARM_KEY2"):
        os.environ["GPU_FARM_KEY2"] = "ictlab-3826958923wfhjdibknscd"
    
    try:
        llm = LLMAccess()
    except Exception as e:
        print(f"CRITICAL ERROR: Failed to initialize LLMAccess: {e}")
        return

    providers = llm.providers
    results = []

    for provider_name, config in providers.items():
        print(f"--- Provider: {provider_name} ({config.get('provider_type', 'openai')}) ---")
        
        # Check if API key is available
        api_key_env = config.get('api_key_env', '')
        if not os.getenv(api_key_env) and not config.get('api_key'):
            print(f"  [SKIP] Missing environment variable: {api_key_env}\n")
            results.append((provider_name, "N/A", "Skipped (No API Key)"))
            continue

        models = config.get('available_models', [])
        if not models:
            print("  [WARN] No models defined for this provider.\n")
            continue

        for model in models:
            print(f"  Testing model: {model}...", end="", flush=True)
            
            try:
                # Use a very short, simple prompt for testing
                prompt = "Respond with 'Success' if you can read this."
                
                # We use a 30s timeout per model to keep the test moving
                response = await llm.send_request_async(
                    prompt=prompt,
                    provider_name=provider_name,
                    model=model,
                    timeout=30
                )
                
                if response and ("Success" in response or len(response.strip()) > 0):
                    print(" [OK]")
                    results.append((provider_name, model, "Success"))
                else:
                    print(" [FAILED] (Empty or invalid response)")
                    results.append((provider_name, model, "Failed (Empty)"))
            except Exception as e:
                print(f" [ERROR] ({type(e).__name__}: {str(e)})")
                results.append((provider_name, model, f"Error: {type(e).__name__}"))
        print()

    # Final Summary Table
    print("="*60)
    print(f"{'PROVIDER':<15} | {'MODEL':<25} | {'STATUS':<20}")
    print("-"*60)
    for p, m, s in results:
        print(f"{p:<15} | {m[:25]:<25} | {s:<20}")
    print("="*60 + "\n")

if __name__ == "__main__":
    # Handle possible event loop issues on Windows
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    
    try:
        asyncio.run(test_all_models())
    except KeyboardInterrupt:
        print("\nTest cancelled by user.")
