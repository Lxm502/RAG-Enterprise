"""
LLM模块 - 支持多种大语言模型提供商

支持的LLM提供商:
- qwen: 通义千问 (阿里云DashScope)
- deepseek: DeepSeek
- zhipu: 智谱GLM
- openai: OpenAI
- local: 本地模型 (transformers)

配置方式:
1. 系统环境变量 (推荐):
   Windows: $env:DASHSCOPE_API_KEY = "sk-xxxxx"
   Linux/Mac: export DASHSCOPE_API_KEY="sk-xxxxx"

2. .env 文件:
   DASHSCOPE_API_KEY=sk-xxxxx

本地模型配置:
   LOCAL_LLM_ENABLED=true
   LOCAL_LLM_MODEL=Qwen/Qwen2.5-7B-Instruct
"""
from typing import Optional, AsyncGenerator, Any
from abc import ABC, abstractmethod
from loguru import logger
import asyncio

from app.config import settings


class BaseLLM(ABC):
    @abstractmethod
    async def generate(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> str:
        pass
    
    @abstractmethod
    async def generate_stream(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> AsyncGenerator[str, None]:
        pass


def _validate_api_key(api_key: Optional[str], provider: str, env_name: str = None) -> str:
    env_var = env_name or f"{provider}_API_KEY"
    if not api_key:
        raise ValueError(
            f"❌ {provider} API密钥未配置！\n"
            f"请通过以下方式之一配置:\n"
            f"  1. 系统环境变量: $env:{env_var} = 'your-key'\n"
            f"  2. .env 文件: {env_var}=your-key"
        )
    return api_key


class QwenLLM(BaseLLM):
    def __init__(self):
        from openai import AsyncOpenAI
        
        api_key = _validate_api_key(
            settings.get_effective_api_key("qwen"),
            "DASHSCOPE",
            "DASHSCOPE_API_KEY"
        )
        
        self.client = AsyncOpenAI(
            api_key=api_key,
            base_url=settings.QWEN_BASE_URL
        )
        self.model = settings.QWEN_MODEL
        logger.info(f"✅ 初始化通义千问 LLM: {self.model}")
    
    async def generate(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens
        )
        return response.choices[0].message.content
    
    async def generate_stream(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> AsyncGenerator[str, None]:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        stream = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True
        )
        
        async for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content


class LocalLLM(BaseLLM):
    """
    本地模型LLM实现
    
    使用 transformers 库加载和运行本地模型
    支持流式生成和同步生成
    """
    
    def __init__(self):
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer, TextIteratorStreamer
            self.torch = torch
            self.TextIteratorStreamer = TextIteratorStreamer
        except ImportError as e:
            raise ImportError(
                "本地模型需要安装 transformers 和 torch 库\n"
                "请运行: pip install transformers torch accelerate"
            ) from e
        
        self.model_name = settings.LOCAL_LLM_MODEL
        self.device = settings.LOCAL_LLM_DEVICE
        self.max_memory = settings.LOCAL_LLM_MAX_MEMORY
        self.torch_dtype = self._get_torch_dtype(settings.LOCAL_LLM_TORCH_DTYPE)
        
        logger.info(f"正在加载本地模型: {self.model_name}")
        logger.info(f"设备: {self.device}, 数据类型: {settings.LOCAL_LLM_TORCH_DTYPE}")
        
        try:
            # 加载tokenizer
            self.tokenizer = AutoTokenizer.from_pretrained(
                self.model_name,
                trust_remote_code=True
            )
            
            # 确保有pad_token
            if self.tokenizer.pad_token is None:
                self.tokenizer.pad_token = self.tokenizer.eos_token
            
            # 加载模型
            model_kwargs = {
                "trust_remote_code": True,
                "torch_dtype": self.torch_dtype,
            }
            
            # GPU内存限制
            if self.device == "cuda" and self.max_memory:
                model_kwargs["max_memory"] = {0: self.max_memory}
            
            self.model = AutoModelForCausalLM.from_pretrained(
                self.model_name,
                **model_kwargs
            )
            
            # 移动到指定设备
            self.model = self.model.to(self.device)
            self.model.eval()
            
            logger.info(f"✅ 本地模型加载成功: {self.model_name}")
            
        except Exception as e:
            logger.error(f"❌ 本地模型加载失败: {e}")
            raise RuntimeError(f"本地模型加载失败: {e}") from e
    
    def _get_torch_dtype(self, dtype_str: str) -> Any:
        """获取torch数据类型"""
        dtype_map = {
            "auto": "auto",
            "float16": self.torch.float16 if hasattr(self, 'torch') else "float16",
            "bfloat16": self.torch.bfloat16 if hasattr(self, 'torch') else "bfloat16",
            "float32": self.torch.float32 if hasattr(self, 'torch') else "float32",
        }
        return dtype_map.get(dtype_str.lower(), "auto")
    
    def _build_messages(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None
    ) -> str:
        """构建对话消息格式"""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        # 使用tokenizer的apply_chat_template方法
        if hasattr(self.tokenizer, 'apply_chat_template'):
            return self.tokenizer.apply_chat_template(
                messages, 
                tokenize=False, 
                add_generation_prompt=True
            )
        else:
            # 简单的格式化回退
            formatted = ""
            if system_prompt:
                formatted += f"<|system|>\n{system_prompt}\n"
            formatted += f"<|user|>\n{prompt}\n<|assistant|)\n"
            return formatted
    
    async def generate(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> str:
        """同步生成文本"""
        formatted_prompt = self._build_messages(prompt, system_prompt)
        
        inputs = self.tokenizer(
            formatted_prompt, 
            return_tensors="pt",
            padding=True
        ).to(self.device)
        
        # 在线程池中运行同步生成
        loop = asyncio.get_event_loop()
        
        def _generate():
            with self.torch.no_grad():
                outputs = self.model.generate(
                    **inputs,
                    max_new_tokens=max_tokens,
                    temperature=temperature if temperature > 0 else 1.0,
                    do_sample=temperature > 0,
                    top_p=0.9,
                    pad_token_id=self.tokenizer.pad_token_id,
                    eos_token_id=self.tokenizer.eos_token_id,
                )
            return outputs
        
        outputs = await loop.run_in_executor(None, _generate)
        
        # 解码输出，只返回新生成的部分
        generated_text = self.tokenizer.decode(
            outputs[0][inputs["input_ids"].shape[1]:],
            skip_special_tokens=True
        )
        
        return generated_text.strip()
    
    async def generate_stream(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> AsyncGenerator[str, None]:
        """流式生成文本"""
        formatted_prompt = self._build_messages(prompt, system_prompt)
        
        inputs = self.tokenizer(
            formatted_prompt, 
            return_tensors="pt",
            padding=True
        ).to(self.device)
        
        # 创建流式生成器
        streamer = self.TextIteratorStreamer(
            self.tokenizer,
            skip_prompt=True,
            skip_special_tokens=True
        )
        
        # 生成参数
        generation_kwargs = {
            **inputs,
            "max_new_tokens": max_tokens,
            "temperature": temperature if temperature > 0 else 1.0,
            "do_sample": temperature > 0,
            "top_p": 0.9,
            "pad_token_id": self.tokenizer.pad_token_id,
            "eos_token_id": self.tokenizer.eos_token_id,
            "streamer": streamer,
        }
        
        # 在线程中运行生成
        loop = asyncio.get_event_loop()
        
        def _generate():
            with self.torch.no_grad():
                self.model.generate(**generation_kwargs)
        
        # 启动生成任务
        generate_task = loop.run_in_executor(None, _generate)
        
        # 流式返回结果
        try:
            for text in streamer:
                if text:
                    yield text
        finally:
            # 确保生成任务完成
            await generate_task


class DeepSeekLLM(BaseLLM):
    def __init__(self):
        from openai import AsyncOpenAI
        
        api_key = _validate_api_key(
            settings.get_effective_api_key("deepseek"),
            "DEEPSEEK"
        )
        
        self.client = AsyncOpenAI(
            api_key=api_key,
            base_url=settings.DEEPSEEK_BASE_URL
        )
        self.model = settings.DEEPSEEK_MODEL
        logger.info(f"✅ 初始化DeepSeek LLM: {self.model}")
    
    async def generate(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens
        )
        return response.choices[0].message.content
    
    async def generate_stream(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> AsyncGenerator[str, None]:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        stream = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True
        )
        
        async for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content


class ZhipuLLM(BaseLLM):
    def __init__(self):
        from openai import AsyncOpenAI
        
        api_key = _validate_api_key(
            settings.get_effective_api_key("zhipu"),
            "ZHIPU"
        )
        
        self.client = AsyncOpenAI(
            api_key=api_key,
            base_url="https://open.bigmodel.cn/api/paas/v4/"
        )
        self.model = settings.ZHIPU_MODEL
        logger.info(f"✅ 初始化智谱LLM: {self.model}")
    
    async def generate(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens
        )
        return response.choices[0].message.content
    
    async def generate_stream(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> AsyncGenerator[str, None]:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        stream = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True
        )
        
        async for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content


class OpenAILLM(BaseLLM):
    def __init__(self):
        from openai import AsyncOpenAI
        
        api_key = _validate_api_key(
            settings.get_effective_api_key("openai"),
            "OPENAI"
        )
        
        self.client = AsyncOpenAI(
            api_key=api_key,
            base_url=settings.OPENAI_BASE_URL
        )
        self.model = settings.OPENAI_MODEL
        logger.info(f"✅ 初始化OpenAI LLM: {self.model}")
    
    async def generate(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens
        )
        return response.choices[0].message.content
    
    async def generate_stream(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> AsyncGenerator[str, None]:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        stream = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True
        )
        
        async for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content


_llm: Optional[BaseLLM] = None
_local_llm: Optional[BaseLLM] = None


def get_llm(use_local: Optional[bool] = None) -> BaseLLM:
    """
    获取LLM实例
    
    模型类型由配置文件(.env)中的 USE_API_MODEL 控制：
    - True (默认): 使用 API 模型
    - False: 使用本地模型
    
    Args:
        use_local: 可选覆盖配置，None 时使用配置文件设置
        
    Returns:
        BaseLLM: LLM实例
        
    Raises:
        ValueError: 当API密钥未配置或提供商不支持时
        RuntimeError: 当本地模型加载失败时
    """
    global _llm, _local_llm
    
    # 从配置读取模型类型，参数可覆盖
    if use_local is None:
        use_local = not settings.USE_API_MODEL
    
    if use_local:
        # 使用本地模型
        if _local_llm is None:
            logger.info("初始化本地LLM模型")
            try:
                _local_llm = LocalLLM()
            except ImportError as e:
                logger.error(f"❌ 本地模型依赖缺失: {e}")
                raise
            except RuntimeError as e:
                logger.error(f"❌ 本地模型加载失败: {e}")
                raise
        return _local_llm
    else:
        # 使用API模型
        if _llm is None:
            provider = settings.LLM_PROVIDER.lower()
            logger.info(f"初始化LLM提供商: {provider}")
            
            try:
                if provider == "qwen":
                    _llm = QwenLLM()
                elif provider == "deepseek":
                    _llm = DeepSeekLLM()
                elif provider == "zhipu":
                    _llm = ZhipuLLM()
                elif provider == "openai":
                    _llm = OpenAILLM()
                else:
                    raise ValueError(f"不支持的LLM提供商: {provider}")
            except ValueError as e:
                logger.error(str(e))
                logger.error("=" * 60)
                logger.error("请检查配置:")
                logger.error("  系统环境变量: $env:DASHSCOPE_API_KEY = 'your-key'")
                logger.error("  .env 文件: DASHSCOPE_API_KEY=your-key")
                logger.error("=" * 60)
                raise
        return _llm
