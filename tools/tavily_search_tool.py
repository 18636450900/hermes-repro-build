"""Web Search Tool for Hermes Agent.

Provides web search functionality via Tavily API.
Simplified version of production tools/web_tools.py.

生产版参考: tools/web_tools.py
简化版职责: Tavily web search 工具
"""

import json
import logging
import os
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# Tavily API 配置
TAVILY_API_BASE = "https://api.tavily.com"
TAVILY_SEARCH_ENDPOINT = "/search"


class TavilySearchTool:
    """Tavily Web Search 工具（简化版）"""

    def __init__(self, api_key: Optional[str] = None):
    def search(self, query, max_results=5, search_depth="basic", include_answer=False, task_id=None):
        """搜索网页。

        【Tavily API】——为什么选 Tavily：
        - 专为 AI Agent 设计，返回结果含摘要而非原始 HTML
        - 支持 "basic"/"advanced" 搜索深度（advanced 更慢但更准）
        - 可选 AI 生成答案（include_answer=True），适合快速问答

        【search_depth 的区别】：
        - basic：只搜索，速度快（推荐默认）
        - advanced：搜索+内容提取+LLM 总结，慢但结果质量好
        - advanced 适用于复杂问题，basic 适用于简单事实查询
        """
        self.api_key = api_key or os.getenv("TAVILY_API_KEY")

    def search(
        self,
        query: str,
        max_results: int = 5,
        search_depth: str = "basic",
        include_answer: bool = False,
        task_id: str = None
    ) -> str:
        """搜索网页

        Args:
            query: 搜索查询
            max_results: 最大结果数
            search_depth: 搜索深度 ("basic" 或 "advanced")
            include_answer: 是否包含 AI 生成的答案
            task_id: 任务 ID（用于 session 追踪）

        Returns:
            JSON 格式搜索结果
        """
        if not self.api_key:
            return json.dumps({
                "error": "TAVILY_API_KEY environment variable is not set",
                "results": []
            }, ensure_ascii=False)

        try:
            import httpx

            payload = {
                "query": query,
                "max_results": min(max_results, 10),
                "search_depth": search_depth,
                "include_answer": include_answer,
                "api_key": self.api_key,
            }

            url = f"{TAVILY_API_BASE}{TAVILY_SEARCH_ENDPOINT}"

            with httpx.Client(timeout=30) as client:
                response = client.post(url, json=payload)
                response.raise_for_status()
                data = response.json()

            # 标准化返回格式
            results = []
            for doc in data.get("results", []):
                results.append({
                    "title": doc.get("title", ""),
                    "url": doc.get("url", ""),
                    "content": doc.get("content", ""),
                    "score": doc.get("score", 0.0),
                })

            # 添加可选的 AI 答案
            answer = data.get("answer", "")
            if answer:
                results.insert(0, {
                    "title": "📝 AI 摘要",
                    "url": "",
                    "content": answer,
                    "score": 1.0,
                })

            return json.dumps({
                "query": query,
                "result_count": len(results),
                "results": results
            }, ensure_ascii=False, indent=2)

        except Exception as e:
            logger.error(f"Tavily search failed: {e}")
            return json.dumps({
                "error": str(e),
                "results": []
            }, ensure_ascii=False)

    def extract(
        self,
        urls: List[str],
        task_id: str = None
    ) -> str:
        """提取网页内容

        Args:
            urls: 网页 URL 列表
            task_id: 任务 ID

        Returns:
            JSON 格式的提取结果
        """
        if not self.api_key:
            return json.dumps({
                "error": "TAVILY_API_KEY environment variable is not set"
            }, ensure_ascii=False)

        try:
            import httpx

            payload = {
                "urls": urls[:5],  # 限制最多5个URL
                "api_key": self.api_key,
            }

            url = f"{TAVILY_API_BASE}/extract"

            with httpx.Client(timeout=60) as client:
                response = client.post(url, json=payload)
                response.raise_for_status()
                data = response.json()

            results = []
            for doc in data.get("results", []):
                results.append({
                    "url": doc.get("url", ""),
                    "raw_content": doc.get("raw_content", ""),
                    "extract_success": doc.get("extract_success", False),
                })

            return json.dumps({
                "extract_count": len(results),
                "results": results
            }, ensure_ascii=False, indent=2)

        except Exception as e:
            logger.error(f"Tavily extract failed: {e}")
            return json.dumps({
                "error": str(e)
            }, ensure_ascii=False)


# 注册工具
def tavily_search_tool(query: str, max_results: int = 5, search_depth: str = "basic", task_id: str = None) -> str:
    """Tavily Web Search 工具（简化版）

    通过 Tavily API 搜索互联网，返回相关的网页结果。

    Args:
        query: 搜索查询
        max_results: 最大结果数（1-10）
        search_depth: 搜索深度
        task_id: 任务 ID

    Returns:
        JSON 格式的搜索结果
    """
    tool = TavilySearchTool()
    return tool.search(query=query, max_results=max_results, search_depth=search_depth, task_id=task_id)


def tavily_extract_tool(urls: str, task_id: str = None) -> str:
    """Tavily Web Extract 工具（简化版）

    从指定网页提取主要内容。

    Args:
        urls: 逗号分隔的 URL 列表
        task_id: 任务 ID

    Returns:
        JSON 格式的提取结果
    """
    tool = TavilySearchTool()
    url_list = [u.strip() for u in urls.split(",") if u.strip()]
    return tool.extract(urls=url_list, task_id=task_id)
