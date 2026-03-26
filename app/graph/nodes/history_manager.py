from typing import Dict, Any
from loguru import logger

from app.graph.state import RAGState
from app.core.llm import get_llm


async def history_manager_node(state: RAGState) -> Dict[str, Any]:
    chat_history = state.get("chat_history", [])
    history_summary = state.get("history_summary", "")
    
    if not chat_history:
        return {
            "chat_history": [],
            "history_summary": ""
        }
    
    if len(chat_history) <= 3:
        return {
            "chat_history": chat_history,
            "history_summary": history_summary
        }
    
    try:
        llm = get_llm()
        
        recent_history = chat_history[-3:]
        old_history = chat_history[:-3]
        
        history_text = []
        for msg in old_history:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            history_text.append(f"{role}: {content}")
        
        history_input = "\n".join(history_text)
        
        system_prompt = """你是一个专业的对话历史总结助手。请简洁地总结对话的关键信息。

要求:
1. 总结要准确、简洁、有条理
2. 突出对话的核心话题和重要观点
3. 不要加入额外的信息
4. 控制在200字以内"""
        
        prompt = f"""请总结以下对话历史的关键信息:

{history_input}

总结:"""
        
        summary = await llm.generate(
            prompt,
            system_prompt=system_prompt,
            temperature=0.3,
            max_tokens=200
        )
        
        logger.info(f"历史记录总结完成，旧记录数: {len(old_history)}, 保留记录数: {len(recent_history)}")
        
        return {
            "chat_history": recent_history,
            "history_summary": summary
        }
    
    except Exception as e:
        logger.error(f"历史记录总结失败: {e}，使用完整原始记录")
        return {
            "chat_history": chat_history,
            "history_summary": history_summary
        }
