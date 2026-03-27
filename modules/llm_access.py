from openai import OpenAI, AsyncOpenAI
import os
import json
import time
import concurrent.futures
import httpx
import asyncio
import re
from typing import Optional, Dict, Any
try:
    import anthropic
except ImportError:
    anthropic = None
try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None
    types = None

# Sanitize OLLAMA_HOST if it exists to prevent library crash due to trailing dots
if 'OLLAMA_HOST' in os.environ:
    host = os.environ['OLLAMA_HOST']
    if host.endswith('.'):
        os.environ['OLLAMA_HOST'] = host.rstrip('.')

try:
    from ollama import Client as OllamaClient, AsyncClient as OllamaAsyncClient
except Exception:
    OllamaClient = None
    OllamaAsyncClient = None

class LLMAccess:
    def __init__(self, providers_file='config/llm_providers.json', max_concurrent_requests=10):
        self.providers = self.load_providers(providers_file)
        self.clients = {}
        self.async_clients = {}
        self.max_concurrent_requests = max_concurrent_requests
        self._semaphore = None  # Will be created in async context
        self._semaphore_loop = None
        self.usage_stats = self._init_usage_stats()

    def _init_usage_stats(self) -> Dict[str, Any]:
        return {
            "total_requests": 0,
            "total_prompt_tokens": 0,
            "total_completion_tokens": 0,
            "total_tokens": 0,
            "by_provider": {},
            "by_model": {}
        }

    def reset_usage_stats(self) -> None:
        self.usage_stats = self._init_usage_stats()

    def get_usage_stats(self) -> Dict[str, Any]:
        return self.usage_stats

    def _record_usage(self, provider_type: str, model: str, response) -> None:
        try:
            prompt_tokens = 0
            completion_tokens = 0
            total_tokens = 0

            if provider_type == "openai":
                usage = getattr(response, "usage", None)
                if usage:
                    prompt_tokens = getattr(usage, "prompt_tokens", 0) or 0
                    completion_tokens = getattr(usage, "completion_tokens", 0) or 0
                    total_tokens = getattr(usage, "total_tokens", 0) or 0
            elif provider_type == "anthropic":
                usage = getattr(response, "usage", None)
                if usage:
                    prompt_tokens = getattr(usage, "input_tokens", 0) or 0
                    completion_tokens = getattr(usage, "output_tokens", 0) or 0
                    total_tokens = prompt_tokens + completion_tokens
            elif provider_type == "google":
                usage_meta = getattr(response, "usage_metadata", None)
                if usage_meta:
                    prompt_tokens = getattr(usage_meta, "prompt_token_count", 0) or 0
                    completion_tokens = getattr(usage_meta, "candidates_token_count", 0) or 0
                    total_tokens = getattr(usage_meta, "total_token_count", 0) or 0
                else:
                    usage_meta = getattr(response, "usageMetadata", None)
                    if usage_meta:
                        prompt_tokens = getattr(usage_meta, "promptTokenCount", 0) or 0
                        completion_tokens = getattr(usage_meta, "candidatesTokenCount", 0) or 0
                        total_tokens = getattr(usage_meta, "totalTokenCount", 0) or 0
            elif provider_type == "ollama":
                # Ollama usage (token counts are usually in prompt_eval_count and eval_count)
                if hasattr(response, 'prompt_eval_count'):
                    prompt_tokens = response.prompt_eval_count
                elif isinstance(response, dict) and 'prompt_eval_count' in response:
                    prompt_tokens = response['prompt_eval_count']
                
                if hasattr(response, 'eval_count'):
                    completion_tokens = response.eval_count
                elif isinstance(response, dict) and 'eval_count' in response:
                    completion_tokens = response['eval_count']
                
                total_tokens = prompt_tokens + completion_tokens

            self.usage_stats["total_requests"] += 1
            self.usage_stats["total_prompt_tokens"] += prompt_tokens
            self.usage_stats["total_completion_tokens"] += completion_tokens
            self.usage_stats["total_tokens"] += total_tokens

            provider_bucket = self.usage_stats["by_provider"].setdefault(provider_type, {
                "requests": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0
            })
            provider_bucket["requests"] += 1
            provider_bucket["prompt_tokens"] += prompt_tokens
            provider_bucket["completion_tokens"] += completion_tokens
            provider_bucket["total_tokens"] += total_tokens

            model_bucket = self.usage_stats["by_model"].setdefault(model, {
                "requests": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0
            })
            model_bucket["requests"] += 1
            model_bucket["prompt_tokens"] += prompt_tokens
            model_bucket["completion_tokens"] += completion_tokens
            model_bucket["total_tokens"] += total_tokens
        except Exception:
            # Usage tracking should never break the request flow
            pass

    def load_providers(self, providers_file):
        with open(providers_file, 'r') as f:
            return json.load(f)

    def _get_api_key(self, provider_name: str) -> str:
        """Get API key for provider, raising error only if key is missing"""
        provider_config = self.providers.get(provider_name)
        if not provider_config:
            raise ValueError(f"Provider '{provider_name}' not found in configuration")
        
        api_key = provider_config.get('api_key') or os.getenv(provider_config.get('api_key_env', ''))
        if not api_key:
            raise ValueError(f"API key not found for provider '{provider_name}'. Please set the environment variable '{provider_config.get('api_key_env', '')}'")
        
        return api_key
    
    def is_provider_available(self, provider_name: str) -> bool:
        """Check if a provider has a valid API key without raising an error"""
        try:
            self._get_api_key(provider_name)
            return True
        except (ValueError, KeyError):
            return False
    
    def get_available_providers(self) -> list:
        """Get list of provider names that have valid API keys"""
        available = []
        for provider_name in self.providers.keys():
            if self.is_provider_available(provider_name):
                available.append(provider_name)
        return available
    
    def get_client(self, provider_name):
        """Get or create a client for the provider (synchronous)"""
        if provider_name not in self.clients:
            provider_config = self.providers.get(provider_name)
            if not provider_config:
                raise ValueError(f"Provider '{provider_name}' not found in configuration")
            
            provider_type = provider_config.get('provider_type', 'openai')
            api_key = self._get_api_key(provider_name)
            
            # Temporarily remove proxy environment variables to avoid conflicts
            proxy_vars = ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy', 'ALL_PROXY', 'all_proxy']
            saved_proxies = {}
            for var in proxy_vars:
                if var in os.environ:
                    saved_proxies[var] = os.environ[var]
                    del os.environ[var]
            
            try:
                if provider_type == 'openai':
                    # Create a custom httpx client without proxy support
                    http_client = httpx.Client(
                        trust_env=False,
                        timeout=300.0
                    )
                    self.clients[provider_name] = OpenAI(
                        api_key=api_key,
                        base_url=provider_config.get('base_url', 'https://api.openai.com/v1'),
                        http_client=http_client
                    )
                elif provider_type == 'ollama':
                    if OllamaClient is None:
                        raise ImportError("ollama package is not installed. Please install it with: pip install ollama")
                    
                    # Custom host from config if available (e.g. for cloud)
                    host = provider_config.get('base_url') or 'http://localhost:11434'
                    
                    # For cloud API, we might need headers
                    headers = {}
                    if api_key and api_key != "OLLAMA":
                        headers['Authorization'] = f'Bearer {api_key}'
                    
                    self.clients[provider_name] = OllamaClient(
                        host=host,
                        headers=headers
                    )
                elif provider_type == 'anthropic':
                    if anthropic is None:
                        raise ImportError("anthropic package is not installed. Please install it with: pip install anthropic")
                    self.clients[provider_name] = anthropic.Anthropic(api_key=api_key)
                elif provider_type == 'google':
                    if genai is None:
                        raise ImportError("google-genai package is not installed. Please install it with: pip install google-genai")
                    self.clients[provider_name] = genai.Client(api_key=api_key)
                else:
                    raise ValueError(f"Unknown provider type: {provider_type}")
            finally:
                # Restore proxy environment variables
                for var, value in saved_proxies.items():
                    os.environ[var] = value
                    
        return self.clients[provider_name]
    
    def get_async_client(self, provider_name):
        """Get or create an async client for the provider"""
        if provider_name not in self.async_clients:
            provider_config = self.providers.get(provider_name)
            if not provider_config:
                raise ValueError(f"Provider '{provider_name}' not found in configuration")
            
            provider_type = provider_config.get('provider_type', 'openai')
            api_key = self._get_api_key(provider_name)
            
            # Temporarily remove proxy environment variables to avoid conflicts
            proxy_vars = ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy', 'ALL_PROXY', 'all_proxy']
            saved_proxies = {}
            for var in proxy_vars:
                if var in os.environ:
                    saved_proxies[var] = os.environ[var]
                    del os.environ[var]
            
            try:
                if provider_type == 'openai':
                    async_http_client = httpx.AsyncClient(
                        trust_env=False,
                        timeout=300.0
                    )
                    self.async_clients[provider_name] = AsyncOpenAI(
                        api_key=api_key,
                        base_url=provider_config.get('base_url', 'https://api.openai.com/v1'),
                        http_client=async_http_client
                    )
                elif provider_type == 'ollama':
                    if OllamaAsyncClient is None:
                        raise ImportError("ollama package is not installed. Please install it with: pip install ollama")
                    
                    host = provider_config.get('base_url') or 'http://localhost:11434'
                    headers = {}
                    if api_key and api_key != "OLLAMA":
                        headers['Authorization'] = f'Bearer {api_key}'
                        
                    self.async_clients[provider_name] = OllamaAsyncClient(
                        host=host,
                        headers=headers
                    )
                elif provider_type == 'anthropic':
                    if anthropic is None:
                        raise ImportError("anthropic package is not installed. Please install it with: pip install anthropic")
                    self.async_clients[provider_name] = anthropic.AsyncAnthropic(api_key=api_key)
                elif provider_type == 'google':
                    if genai is None:
                        raise ImportError("google-genai package is not installed. Please install it with: pip install google-genai")
                    # Google GenAI uses the same client for sync and async (access via .aio)
                    self.async_clients[provider_name] = genai.Client(api_key=api_key)
                else:
                    raise ValueError(f"Unknown provider type: {provider_type}")
            finally:
                # Restore proxy environment variables
                for var, value in saved_proxies.items():
                    os.environ[var] = value
                    
        return self.async_clients[provider_name]
    
    def _calculate_backoff_delay(self, attempt: int, base_delay: float = 1.0, max_delay: float = 60.0) -> float:
        """Calculate exponential backoff delay"""
        delay = min(base_delay * (2 ** attempt), max_delay)
        # Add small random jitter to avoid thundering herd
        import random
        jitter = random.uniform(0, delay * 0.1)
        return delay + jitter

    def _prepare_prompt(self, prompt: str, provider_config: Dict[str, Any], model: str) -> str:
        """Bound prompt size to reduce provider engine failures on long-memory runs."""
        if not isinstance(prompt, str):
            return str(prompt)

        max_prompt_chars = provider_config.get('max_prompt_chars')
        if not isinstance(max_prompt_chars, int) or max_prompt_chars <= 0:
            max_prompt_chars = 18000

        if len(prompt) <= max_prompt_chars:
            return prompt

        # Keep both instruction head and most recent tail context.
        head = max_prompt_chars // 2
        tail = max_prompt_chars - head
        trimmed = (
            prompt[:head]
            + "\n\n[... PROMPT TRUNCATED FOR STABILITY ...]\n\n"
            + prompt[-tail:]
        )
        print(
            f"Prompt truncated for model {model}: "
            f"{len(prompt)} -> {len(trimmed)} chars"
        )
        return trimmed

    def _sanitize_model_output(self, content: str, provider_config: Dict[str, Any]) -> str:
        """Strip model-injected thinking and keep only allowed tags when configured."""
        if not isinstance(content, str):
            content = str(content)

        text = content.strip()
        if not text:
            return text

        strip_thinking = bool(provider_config.get('strip_thinking_tags', True))
        enforce_tag_only = bool(provider_config.get('enforce_tag_only_output', True))

        if strip_thinking:
            # Remove paired internal-reasoning blocks first.
            disallowed_blocks = [
                "think",
                "thinking",
                "analysis",
                "reasoning",
            ]
            for tag in disallowed_blocks:
                text = re.sub(
                    rf"<{tag}[^>]*>.*?</{tag}>",
                    "",
                    text,
                    flags=re.IGNORECASE | re.DOTALL,
                )

            # Remove stray open/close reasoning tags if model emits malformed markup.
            text = re.sub(
                r"</?(think|thinking|analysis|reasoning)\b[^>]*>",
                "",
                text,
                flags=re.IGNORECASE,
            )

        text = text.strip()
        if not text or not enforce_tag_only:
            return text

        allowed_tags = ["Reflection", "Strategy", "StrategyReasoning", "Intention", "Action"]
        matches = []
        for tag in allowed_tags:
            for m in re.finditer(
                rf"<{tag}>(.*?)</{tag}>",
                text,
                flags=re.IGNORECASE | re.DOTALL,
            ):
                inner = m.group(1).strip()
                if inner:
                    canonical = tag
                    matches.append((m.start(), f"<{canonical}>{inner}</{canonical}>"))

        if not matches:
            return text

        matches.sort(key=lambda x: x[0])
        compact = "\n".join([item[1] for item in matches]).strip()
        return compact or text

    def _is_official_openai_endpoint(self, provider_config: Dict[str, Any]) -> bool:
        """Return True for official OpenAI API endpoints where custom extra_body params are rejected."""
        base_url = str(provider_config.get('base_url', 'https://api.openai.com/v1')).lower()
        return 'api.openai.com' in base_url

    def _sanitize_ollama_options(self, provider_config: Dict[str, Any]) -> Dict[str, Any]:
        """Keep safe Ollama generation options and drop unsupported meta keys."""
        raw = provider_config.get('extra_body', {})
        if not isinstance(raw, dict):
            return {}

        blocked_keys = {'chat_template_kwargs'}
        return {
            k: v for k, v in raw.items()
            if k not in blocked_keys and v is not None
        }
    
    async def send_request_async(self, prompt, provider_name, model, max_retries=5, timeout=120):
        """
        Async version of send_request with exponential backoff retry and semaphore control.
        This allows multiple requests to be made in parallel while controlling concurrency.
        Supports OpenAI, Anthropic Claude, and Google Gemini.
        """
        provider_config = self.providers.get(provider_name)
        if not provider_config:
            raise ValueError(f"Provider '{provider_name}' not found in configuration")
        
        provider_type = provider_config.get('provider_type', 'openai')
        prompt = self._prepare_prompt(prompt, provider_config, model)
        
        # Increase timeout for o1 models as they are reasoning models and take longer
        if model.startswith("o"):
            timeout = 300  # 5 minutes for o1 models
            print(f"Using extended timeout ({timeout}s) for reasoning model: {model}")
        
        retries = 0
        last_exception = None
        
        # Create or get semaphore in current async loop to control concurrency
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if self._semaphore is None or self._semaphore_loop is not loop:
            self._semaphore = asyncio.Semaphore(self.max_concurrent_requests)
            self._semaphore_loop = loop
        
        async with self._semaphore:
            use_minimal_payload = False
            while retries <= max_retries:
                try:
                    content = None
                    
                    if provider_type == 'openai':
                        client = self.get_async_client(provider_name)
                        is_official_openai = self._is_official_openai_endpoint(provider_config)
                        use_max_completion_tokens = (
                            not model.startswith("o") and (
                                model.startswith("gpt-5") or 
                                model.startswith("o3-") or 
                                model.startswith("o4-")
                            )
                        )
                        
                        if not model.startswith("o"):
                            supports_temperature = not model.startswith("gpt-5")
                            
                            # Merge extra_body from config if available
                            config_extra_body = provider_config.get('extra_body', {})
                            disable_extra_body = bool(provider_config.get('disable_extra_body', False))
                            api_params = {
                                "model": model,
                                "messages": [{"role": "user", "content": prompt}]
                            }

                            if (
                                not is_official_openai
                                and not disable_extra_body
                                and not use_minimal_payload
                                and isinstance(config_extra_body, dict)
                                and config_extra_body
                            ):
                                api_params["extra_body"] = config_extra_body.copy()
                            
                            if supports_temperature:
                                api_params["temperature"] = 0.6
                                
                            if use_max_completion_tokens:
                                if "extra_body" in api_params:
                                    # Add to existing extra_body
                                    api_params["extra_body"]["max_completion_tokens"] = 2000
                                else:
                                    api_params["max_tokens"] = 2000
                            else:
                                api_params["max_tokens"] = 2000
                            
                            response = await asyncio.wait_for(
                                client.chat.completions.create(**api_params),
                                timeout=timeout
                            )
                        else:
                            response = await asyncio.wait_for(
                                client.chat.completions.create(
                                    model=model,
                                    messages=[{"role": "user", "content": prompt}]
                                ),
                                timeout=timeout
                            )
                        
                        if response and response.choices and len(response.choices) > 0:
                            content = response.choices[0].message.content
                        if response:
                            self._record_usage(provider_type, model, response)
                    
                    elif provider_type == 'ollama':
                        client = self.get_async_client(provider_name)
                        
                        # Use extra_body from config as 'options' for Ollama
                        options = self._sanitize_ollama_options(provider_config)
                        
                        response = await asyncio.wait_for(
                            client.chat(
                                model=model,
                                messages=[{"role": "user", "content": prompt}],
                                options=options
                            ),
                            timeout=timeout
                        )
                        if response and hasattr(response, 'message') and hasattr(response.message, 'content'):
                            content = response.message.content
                        elif isinstance(response, dict) and 'message' in response and 'content' in response['message']:
                            content = response['message']['content']
                        
                        if response:
                            # Ollama response might be different for usage tracking
                            self._record_usage(provider_type, model, response)
                    
                    elif provider_type == 'anthropic':
                        client = self.get_async_client(provider_name)
                        
                        # Extract parameters from extra_body
                        config_extra_body = provider_config.get('extra_body', {})
                        top_k = config_extra_body.get('top_k')
                        
                        api_params = {
                            "model": model,
                            "max_tokens": 2000,
                            "temperature": 0.6,
                            "messages": [{"role": "user", "content": prompt}]
                        }
                        
                        if top_k is not None:
                            api_params["top_k"] = top_k
                            
                        response = await asyncio.wait_for(
                            client.messages.create(**api_params),
                            timeout=timeout
                        )
                        if response and response.content:
                            # Anthropic returns content as a list of content blocks
                            content = "".join([block.text for block in response.content if hasattr(block, 'text')])
                        if response:
                            self._record_usage(provider_type, model, response)
                    
                    elif provider_type == 'google':
                        client = self.get_async_client(provider_name)
                        # Google GenAI uses aio client for async operations
                        async_client = client.aio
                        # Create config object for Google GenAI using types.GenerateContentConfig
                        if types:
                            # Extract parameters from extra_body
                            config_extra_body = provider_config.get('extra_body', {})
                            top_k = config_extra_body.get('top_k')
                            
                            gen_config = {"temperature": 0.6}
                            if top_k is not None:
                                gen_config["top_k"] = top_k
                                
                            config = types.GenerateContentConfig(**gen_config)
                            response = await asyncio.wait_for(
                                async_client.models.generate_content(
                                    model=model,
                                    contents=prompt,
                                    config=config
                                ),
                                timeout=timeout
                            )
                        else:
                            # Fallback: call without config
                            response = await asyncio.wait_for(
                                async_client.models.generate_content(
                                    model=model,
                                    contents=prompt
                                ),
                                timeout=timeout
                            )
                        
                        # Extract text content - response.text should be available directly
                        if response and hasattr(response, 'text') and response.text:
                            content = response.text
                        elif response and hasattr(response, 'candidates') and response.candidates:
                            # Fallback: extract from candidates if text is not directly available
                            candidate = response.candidates[0]
                            if hasattr(candidate, 'content') and hasattr(candidate.content, 'parts'):
                                content_parts = []
                                for part in candidate.content.parts:
                                    if hasattr(part, 'text') and part.text:
                                        content_parts.append(part.text)
                                content = "".join(content_parts) if content_parts else None
                        if response:
                            self._record_usage(provider_type, model, response)
                    
                    # Check if content is None or empty
                    if content is None:
                        raise ValueError("API returned None content")
                    if not content.strip():
                        raise ValueError(f"API returned empty content for model {model}")

                    content = self._sanitize_model_output(content, provider_config)
                    
                    print('-'*10,'\n',content,'\n','-'*10)
                    return content
                        
                except asyncio.TimeoutError:
                    error_msg = f"Request timed out after {timeout} seconds"
                    print(f"Timeout error for model {model}: {error_msg}")
                    last_exception = TimeoutError(error_msg)
                    
                except Exception as e:
                    error_msg = str(e)
                    error_type = type(e).__name__
                    print(f"API request failed (attempt {retries + 1}/{max_retries + 1}) for model {model}:")
                    print(f"  Error type: {error_type}")
                    print(f"  Error message: {error_msg}")
                    last_exception = e

                    # For OpenAI-compatible backends, retry once with a minimal payload after 500 errors.
                    if (
                        provider_type == 'openai'
                        and not use_minimal_payload
                        and (
                            "500" in error_msg
                            or "InternalServerError" in error_type
                            or "EngineCore" in error_msg
                        )
                    ):
                        use_minimal_payload = True
                        print("Retrying with minimal OpenAI payload (without extra_body) after server 500...")
                    
                    # Check for quota/rate limit errors (429)
                    if "429" in error_msg or "RESOURCE_EXHAUSTED" in error_msg or "quota" in error_msg.lower():
                        # Try to extract retry delay from error message
                        import re
                        retry_match = re.search(r'retry.*?(\d+(?:\.\d+)?)s', error_msg, re.IGNORECASE)
                        if retry_match:
                            suggested_delay = float(retry_match.group(1))
                            if retries < max_retries:
                                print(f"⚠️  Quota/Rate limit exceeded. Waiting {suggested_delay:.1f}s as suggested by API...")
                                await asyncio.sleep(min(suggested_delay, 60))  # Cap at 60s
                                retries += 1
                                continue
                        else:
                            # If no specific delay, use longer backoff for quota errors
                            if retries < max_retries:
                                backoff_delay = min(self._calculate_backoff_delay(retries) * 2, 60)
                                print(f"⚠️  Quota/Rate limit exceeded. Waiting {backoff_delay:.1f}s before retry...")
                                await asyncio.sleep(backoff_delay)
                                retries += 1
                                continue
                    
                    # For empty content errors, retry immediately with a shorter delay
                    if "empty content" in error_msg.lower() or "none content" in error_msg.lower():
                        if retries < max_retries:
                            print(f"Empty response detected, retrying immediately with shorter delay (2s)...")
                            await asyncio.sleep(2)
                            retries += 1
                            continue
                
                # Exponential backoff retry for other errors
                if retries < max_retries:
                    backoff_delay = self._calculate_backoff_delay(retries)
                    print(f"Retrying after {backoff_delay:.2f} seconds (exponential backoff)...")
                    await asyncio.sleep(backoff_delay)
                    retries += 1
                else:
                    print(f"API request failed, maximum retry attempts reached for model {model}")
                    if last_exception:
                        print(f"Final error: {type(last_exception).__name__}: {str(last_exception)}")
                    return None
            
            return None

    def send_request(self, prompt, provider_name, model, max_retries=5, retry_delay=10, timeout=120):
        """Synchronous version of send_request. Supports OpenAI, Anthropic Claude, and Google Gemini."""
        provider_config = self.providers.get(provider_name)
        if not provider_config:
            raise ValueError(f"Provider '{provider_name}' not found in configuration")
        
        provider_type = provider_config.get('provider_type', 'openai')
        prompt = self._prepare_prompt(prompt, provider_config, model)
        retries = 0
        use_minimal_payload = False
        
        # Increase timeout for o1 models as they are reasoning models and take longer
        if model.startswith("o"):
            timeout = 300  # 5 minutes for o1 models
            print(f"Using extended timeout ({timeout}s) for reasoning model: {model}")
        
        while retries <= max_retries:
            try:
                content = None
                
                if provider_type == 'openai':
                    client = self.get_client(provider_name)
                    is_official_openai = self._is_official_openai_endpoint(provider_config)
                    use_max_completion_tokens = (
                        not model.startswith("o") and (
                            model.startswith("gpt-5") or 
                            model.startswith("o3-") or 
                            model.startswith("o4-")
                        )
                    )
                    
                    with concurrent.futures.ThreadPoolExecutor() as executor:
                        if not model.startswith("o"):
                            supports_temperature = not model.startswith("gpt-5")
                            
                            # Merge extra_body from config if available
                            config_extra_body = provider_config.get('extra_body', {})
                            disable_extra_body = bool(provider_config.get('disable_extra_body', False))
                            api_params = {
                                "model": model,
                                "messages": [{"role": "user", "content": prompt}]
                            }

                            if (
                                not is_official_openai
                                and not disable_extra_body
                                and not use_minimal_payload
                                and isinstance(config_extra_body, dict)
                                and config_extra_body
                            ):
                                api_params["extra_body"] = config_extra_body.copy()
                            
                            if supports_temperature:
                                api_params["temperature"] = 0.6
                                
                            if use_max_completion_tokens:
                                if "extra_body" in api_params:
                                    # Add to existing extra_body
                                    api_params["extra_body"]["max_completion_tokens"] = 2000
                                else:
                                    api_params["max_tokens"] = 2000
                            else:
                                api_params["max_tokens"] = 2000
                            
                            future = executor.submit(
                                client.chat.completions.create,
                                **api_params
                            )
                        else:
                            future = executor.submit(
                                client.chat.completions.create,
                                model=model,
                                messages=[{"role": "user", "content": prompt}]
                            )
                        
                        try:
                            response = future.result(timeout=timeout)
                            if response and getattr(response, 'choices', None):
                                first_choice = response.choices[0]
                                message = getattr(first_choice, 'message', None)
                                content = getattr(message, 'content', None)
                            elif isinstance(response, dict) and response.get('choices'):
                                first_choice = response['choices'][0]
                                message = first_choice.get('message', {}) if isinstance(first_choice, dict) else {}
                                content = message.get('content')
                            
                            if response:
                                self._record_usage(provider_type, model, response)
                        except concurrent.futures.TimeoutError:
                            raise TimeoutError(f"Request timed out after {timeout} seconds")
                
                elif provider_type == 'anthropic':
                    client = self.get_client(provider_name)
                    
                    # Extract parameters from extra_body
                    config_extra_body = provider_config.get('extra_body', {})
                    top_k = config_extra_body.get('top_k')
                    
                    api_params = {
                        "model": model,
                        "max_tokens": 2000,
                        "temperature": 0.6,
                        "messages": [{"role": "user", "content": prompt}]
                    }
                    
                    if top_k is not None:
                        api_params["top_k"] = top_k
                        
                    with concurrent.futures.ThreadPoolExecutor() as executor:
                        future = executor.submit(
                            client.messages.create,
                            **api_params
                        )
                        try:
                            response = future.result(timeout=timeout)
                            if response and response.content:
                                content = "".join([block.text for block in response.content if hasattr(block, 'text')])
                            if response:
                                self._record_usage(provider_type, model, response)
                        except concurrent.futures.TimeoutError:
                            raise TimeoutError(f"Request timed out after {timeout} seconds")
                
                elif provider_type == 'google':
                    client = self.get_client(provider_name)
                    with concurrent.futures.ThreadPoolExecutor() as executor:
                        # Create config using types.GenerateContentConfig
                        if types:
                            # Extract parameters from extra_body
                            config_extra_body = provider_config.get('extra_body', {})
                            top_k = config_extra_body.get('top_k')
                            
                            gen_config = {"temperature": 0.6}
                            if top_k is not None:
                                gen_config["top_k"] = top_k
                                
                            config = types.GenerateContentConfig(**gen_config)
                            future = executor.submit(
                                client.models.generate_content,
                                model=model,
                                contents=prompt,
                                config=config
                            )
                        else:
                            # Fallback: call without config
                            future = executor.submit(
                                client.models.generate_content,
                                model=model,
                                contents=prompt
                            )
                        try:
                            response = future.result(timeout=timeout)
                            # Extract text content - response.text should be available directly
                            if response and hasattr(response, 'text') and response.text:
                                content = response.text
                            elif response and hasattr(response, 'candidates') and response.candidates:
                                # Fallback: extract from candidates if text is not directly available
                                candidate = response.candidates[0]
                                if hasattr(candidate, 'content') and hasattr(candidate.content, 'parts'):
                                    content_parts = []
                                    for part in candidate.content.parts:
                                        if hasattr(part, 'text') and part.text:
                                            content_parts.append(part.text)
                                    content = "".join(content_parts) if content_parts else None
                            if response:
                                self._record_usage(provider_type, model, response)
                        except concurrent.futures.TimeoutError:
                            raise TimeoutError(f"Request timed out after {timeout} seconds")
                
                # Check if content is None or empty
                if content is None:
                    raise ValueError("API returned None content")
                if not content.strip():
                    raise ValueError(f"API returned empty content for model {model}")

                content = self._sanitize_model_output(content, provider_config)
                
                print('-'*10,'\n',content,'\n','-'*10)
                return content
                        
            except Exception as e:
                retries += 1
                error_msg = str(e)
                error_type = type(e).__name__
                print(f"API request failed (attempt {retries}/{max_retries + 1}) for model {model}:")
                print(f"  Error type: {error_type}")
                print(f"  Error message: {error_msg}")

                if (
                    provider_type == 'openai'
                    and not use_minimal_payload
                    and (
                        "500" in error_msg
                        or "InternalServerError" in error_type
                        or "EngineCore" in error_msg
                    )
                ):
                    use_minimal_payload = True
                    print("Retrying with minimal OpenAI payload (without extra_body) after server 500...")
                
                # Check for quota/rate limit errors (429)
                if "429" in error_msg or "RESOURCE_EXHAUSTED" in error_msg or "quota" in error_msg.lower():
                    # Try to extract retry delay from error message
                    import re
                    retry_match = re.search(r'retry.*?(\d+(?:\.\d+)?)s', error_msg, re.IGNORECASE)
                    if retry_match:
                        suggested_delay = float(retry_match.group(1))
                        if retries <= max_retries:
                            print(f"⚠️  Quota/Rate limit exceeded. Waiting {suggested_delay:.1f}s as suggested by API...")
                            time.sleep(min(suggested_delay, 60))  # Cap at 60s
                            continue
                    else:
                        # If no specific delay, use longer backoff for quota errors
                        if retries <= max_retries:
                            backoff_delay = min(retry_delay * 2, 60)
                            print(f"⚠️  Quota/Rate limit exceeded. Waiting {backoff_delay:.1f}s before retry...")
                            time.sleep(backoff_delay)
                            continue
                
                # For empty content errors, retry immediately with a shorter delay
                if "empty content" in error_msg.lower() or "none content" in error_msg.lower():
                    if retries <= max_retries:
                        print(f"Empty response detected, retrying immediately with shorter delay (2s)...")
                        time.sleep(2)
                        continue
                
                if retries <= max_retries:
                    print(f"Retrying after {retry_delay} seconds...")
                    time.sleep(retry_delay)
                else:
                    print(f"API request failed, maximum retry attempts reached for model {model}")
                    print(f"Final error: {error_type}: {error_msg}")
                    return None